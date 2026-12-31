"""Real, local Chromium WebTransport game fleet and exact payload/seat reuse gate.

Build packages/net_link --example h3_fleet -O0 -j1 -o h3-fleet, then:
  python scripts/check_h3_fleet.py ./h3-fleet --provider /absolute/provider.so \
      --chromium /absolute/chromium [--seats 32]

Uses only ephemeral loopback listeners and a generated test leaf with standard
WebTransport SHA-256 pinning (not a TLS bypass). A legitimate excess seat is
refused and one retired seat is re-used. No external service or account.
"""
from pathlib import Path
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time

from playwright.sync_api import sync_playwright
# Do not leave generated Python bytecode inside the source checkout.
sys.dont_write_bytecode = True
from check_net_webtransport import origin, trust_fixture

CLIENT = r"""async ({url, hash, seats}) => {
  const {WebTransportLink} = await import('./link.mjs');
  const config={serverCertificateHashes:[{algorithm:'sha-256',value:new Uint8Array(hash)}]};
  const sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms));
  const links=[];
  const joinAt=[];
  const connected=[];
  const rtts=[];
  const wait=async (fn,reason,timeout=20000)=>{
    const end=performance.now()+timeout;
    while(performance.now()<end) {if(fn())return; await sleep(2);}
    throw Error(reason);
  };
  const make=()=>new WebTransportLink(url,'fleet-demo',20000,config);
  const admit=async (link)=>{
    await wait(()=>link.state!=='joining','join timed out');
    if(link.state!=='open')throw Error('seat refused '+link.reason);
  };
  const payload=(seat,wave,size)=>{
    const data=new Uint8Array(size);
    for(let i=0;i<size;i++)data[i]=(seat*17+wave*31+i*7)&255;
    return data;
  };
  const echo=async (peers,wave)=>{
    const expect=peers.map(([id])=>payload(id,wave,wave%2===0?64:1200));
    const remaining=new Set(peers.keys());
    const sent=[];
    for(const [i,[id,link]] of peers.entries()){
      sent[i]=performance.now();
      if(!(wave%2===0?link.send(expect[i]):link.sendReliable(expect[i])))throw Error('send refused '+id);
    }
    await wait(()=>{
      for(const i of [...remaining]){
        const [id,link]=peers[i];
        if(link.state!=='open')throw Error('seat closed '+id);
        const packets=link.take();
        if(!packets.length)continue;
        if(packets.length!==1||packets[0].length!==expect[i].length||
           packets[0].some((byte,j)=>byte!==expect[i][j]))throw Error('wrong echo '+id);
        rtts.push(performance.now()-sent[i]);
        remaining.delete(i);
      }
      return remaining.size===0;
    },'echo timed out');
  };
  try {
    // All seats stay simultaneously live; joining batches of four avoids
    // measuring browser startup burst rather than sustained session scaling.
    for(let i=0;i<seats;i+=4){
      const batch=[];
      for(let j=i;j<Math.min(i+4,seats);j++){joinAt[j]=performance.now();links[j]=make();batch.push(admit(links[j]).then(()=>{connected[j]=performance.now()-joinAt[j];}));}
      await Promise.all(batch);
    }
    const excess=make();
    try{
      await wait(()=>excess.state!=='joining','excess seat did not receive a decision');
      if(!['failed','refused'].includes(excess.state))throw Error('capacity exceeded');
    }finally{excess.close();}
    for(let wave=0;wave<8;wave++){
      await echo(links.map((link,id)=>[id,link]),wave);
      await sleep(50);
    }
    if(links.some(link=>link.dropped!==0))throw Error('unexpected dropped packets');
    links[0].close();
    await wait(()=>links[0].state==='closed','retired seat did not close');
    const replacement=make();
    links[0]=replacement;
    await admit(replacement);
    await echo([[seats,replacement]],8);
    if(links.some(link=>link.dropped!==0))throw Error('unexpected dropped packets');
    const sorted=values=>values.slice().sort((a,b)=>a-b);
    const pct=(values,p)=>sorted(values)[Math.min(values.length-1,Math.ceil(values.length*p)-1)];
    return {seats,echoes:rtts.length,recycled:true,capacityRefused:true,
      joinP50Ms:pct(connected,.5),joinP99Ms:pct(connected,.99),
      echoP50Ms:pct(rtts,.5),echoP99Ms:pct(rtts,.99)};
  }finally{for(const link of links)if(link)link.close();}
}"""


def sampler(process, stop, record):
    """Linux receipt only. Unavailable process counters are not estimated."""
    path = Path(f"/proc/{process.pid}/status")
    ticks_per_second = os.sysconf("SC_CLK_TCK") if sys.platform.startswith("linux") else 0
    while not stop.wait(.025):
        try:
            values = dict(line.split(":", 1) for line in path.read_text().splitlines() if ":" in line)
            record["rssKiB"] = max(record.get("rssKiB", 0), int(values["VmRSS"].split()[0]))
            record["threads"] = max(record.get("threads", 0), int(values["Threads"].strip()))
            if ticks_per_second:
                fields = path.with_name("stat").read_text().rsplit(")", 1)[1].split()
                record["cpuMsObserved"] = max(record.get("cpuMsObserved", 0),
                    (int(fields[11]) + int(fields[12])) * 1000 / ticks_per_second)
        except (FileNotFoundError, KeyError, ValueError):
            return


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--provider", type=Path, required=True)
    parser.add_argument("--chromium", required=True)
    parser.add_argument("--seats", type=int, default=32, choices=range(1,49))
    args = parser.parse_args()
    binary, provider = args.binary.resolve(strict=True), args.provider.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="sprout-h3-fleet-") as work:
        root=Path(work)
        hash_bytes=trust_fixture(root)
        site=root/"site"
        site.mkdir()
        (site/"index.html").write_text("<!doctype html><meta charset=utf-8><title>Local Sprout H3 fleet</title>")
        shutil.copyfile(Path(__file__).resolve().parents[1]/"packages/net_link/browser/link.mjs",site/"link.mjs")
        stop=threading.Event()
        record={}
        process=None
        log=root/"server.log"
        try:
            with origin(root,site) as address:
                (root/"provider-path").write_text(str(provider))
                (root/"h3-origin").write_text(address)
                with log.open("wb") as stream:
                    process=subprocess.Popen([str(binary),str(root),str(args.seats)],stdout=stream,stderr=subprocess.STDOUT)
                monitor=threading.Thread(target=sampler,args=(process,stop,record),daemon=True)
                monitor.start()
                deadline=time.monotonic()+10
                port=root/"port"
                while not port.is_file() or not port.read_text().strip():
                    if process.poll() is not None or time.monotonic()>deadline: raise RuntimeError("fleet server did not start")
                    time.sleep(.025)
                url=f"https://localhost:{int(port.read_text())}/game"
                with sync_playwright() as pw:
                    browser=pw.chromium.launch(executable_path=args.chromium,headless=True,
                        args=["--disable-dev-shm-usage","--no-proxy-server",
                              "--host-resolver-rules=MAP localhost 127.0.0.1"],
                        env={**os.environ,"HOME":work,"XDG_CONFIG_HOME":str(root/".config"),"XDG_CACHE_HOME":str(root/".cache")})
                    page=browser.new_page(ignore_https_errors=False)
                    page.goto(address)
                    assert page.evaluate("isSecureContext")
                    print(page.evaluate(CLIENT,dict(url=url,hash=hash_bytes,seats=args.seats)),flush=True)
                    assert process.wait(timeout=10)==0
                    browser.close()
            assert f"peak={args.seats} echoes={args.seats*8+1} remaining=0" in log.read_text()
            stop.set()
            monitor.join(timeout=1)
            print("native server sampled peak:",record)
        finally:
            stop.set()
            if process is not None:
                if process.poll() is None: process.kill()
                process.wait()
            if log.exists(): print(log.read_text(),end="")


if __name__=="__main__":
    main()
