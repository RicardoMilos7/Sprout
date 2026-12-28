# First-time player walkthrough

Release maintainers: three independent newcomers must complete a first game for [#130](https://github.com/RicardoMilos7/Sprout/issues/130). A scripted run, an existing contributor or someone watching a demonstration is not a newcomer result. Do not mark the gate complete on that evidence.

1. Give the participant the **release version**, its [start page](README.md), a supported development desktop and a writable folder. Ask which tutorial they choose; record the OS and architecture. Do not set up a hidden engine checkout or silently fix their project for them.
2. Let them install the tools, open the starter, change the rule, play, export and launch the unpacked ZIP. Note the first step where they need help, the exact error and their expectation. They need not share names, machine identifiers, home paths or screen recordings.
3. If you help, record the step and whether they could continue. Ask them to explain what controls the game’s win condition. A screenshot or a successful CLI build alone does not count as finishing.
4. File or fix every blocker, link the change and repeat the failed step on the same release or its successor. Preserve results for earlier releases. Count actual completed sessions, not attempts.

For each session record: anonymous run number, release and OS, 2D or 3D, source install result, first Play, rule changed, ZIP launched, first blocker, help given, link to fix/issue and retest result. Record `not run` rather than guessing. The [automated route](cliff-hop.md#reproduce-the-original-game-ending) complements this check; it cannot judge whether an instruction made sense.
