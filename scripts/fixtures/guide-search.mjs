// Exercise shipped, generated documentation, not a second search engine.
export async function verify() {
    const frame = document.createElement("iframe");
    const ready = new Promise((ok, no) => { frame.onload = ok; frame.onerror = no; });
    frame.src = "./api/index.html"; document.body.append(frame); await ready;
    const doc = frame.contentDocument;
    const must = (value, message) => { if (!value) throw Error(message); };
    const input=doc.querySelector("#search"), drawer=doc.querySelector("#search-drawer");
    const results=doc.querySelector("#search-results"), content=doc.querySelector("#content");
    const set = text => { input.value=text; input.dispatchEvent(new Event("input",{bubbles:true})); };
    try {
        doc.querySelector("#search-toggle").click();
        must(!drawer.hidden && doc.activeElement===input,"the search control does not open and focus search");
        for (const word of ["Query","Transform","Commands"]) {
            set(word);
            const exact = [...results.querySelectorAll("a.result")]
                .find(a => a.querySelector("strong")?.textContent==="sprout_game."+word);
            must(!results.hidden && content.hidden && exact, "public API not found: "+word);
            const url=new URL(exact.href);
            must(url.origin===location.origin && url.pathname.includes("/api/"),"result links outside this API version");
            const response=await fetch(url);
            must(response.ok, "broken public definition link: "+url.pathname);
            const parsed=new DOMParser().parseFromString(await response.text(),"text/html");
            must(parsed.querySelector("h1")?.textContent.includes(word), "wrong definition for "+word);
        }
        set("zxSproutNoSuchDefinition");
        must(!results.hidden && results.querySelectorAll("a.result").length===0 &&
             /no results/i.test(results.textContent), "missing-symbol query falsely returned a definition");
        input.dispatchEvent(new KeyboardEvent("keydown",{key:"Escape",bubbles:true}));
        must(drawer.hidden && results.hidden && !content.hidden && input.value==="","Escape did not restore docs");
        // Navigation, not only an index fetch: follow the search UI through to
        // the actual definition page using its keyboard shortcut.
        doc.dispatchEvent(new KeyboardEvent("keydown",{key:"/",bubbles:true}));
        set("sprout_game.Commands");
        must(results.querySelector("a.result strong")?.textContent==="sprout_game.Commands",
             "fully qualified command did not resolve to the public API");
        const navigated=new Promise((ok,no)=>{frame.onload=ok; frame.onerror=no;});
        input.dispatchEvent(new KeyboardEvent("keydown",{key:"Enter",bubbles:true}));
        await navigated;
        must(frame.contentDocument.querySelector("h1")?.textContent.includes("Commands"),
             "Enter did not navigate to the correct definition");
        return "Generated game API: UI search and reachable definition pages for Query, Transform, Commands; missing symbol, Escape and keyboard navigation passed.";
    } finally { frame.remove(); }
}
