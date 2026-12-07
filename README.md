# GTA San Andreas: Definitive Edition — 100% Save Editor

```
--==========-----------------=-----------=---========---------------------------
-===========------=-------::.             :--========---------------------------
--========-----------..    :=*#%########%*:. .:-====----------------------------
------------------:  :=*%@@@@@@@@@@@@@@@@@@@@*-..--==---------------------------
---------------:  :#@@@@@@@@@@@%%%%%####**##@@@@+:.-----------------------------
-------------- .+@@@@@%###***+++++++++++++++==+#@@%.----------------------------
--==--------: *@@@@*+=+++++++++++**+++*********++*@* ---------------------------
--==-------:.@@@#+==++++****+++++**++************++@+ --------------------------
----------- @@@#=++**********+*********++++********#@- -------------------------
----------- @@%++*******++++++++*+*++++*****#####***%@:.---===------------------
----------:.@@#****************************+****++*#*@@ -======-----------------
----------.-@@#+*****####*****+********+===----==++*#%@-.======-----------------
---------- *@@%+***#*+++==---====++++++===+*#%@@@@@%##@# ======-----------------
--------== %@@@+**#+=+++++++**++++=++++#%%@@@@@@@%%@%#@@ -=====-----------------
---------- *@@@***+*@@@@@@@@@@@@@%#***#@@@@@@@@@@@@@@%%@..:--==-----------------
----------.:@@@****%%%%%%%%@@@@@@@@%##%@@@@@@%@@@%%@@@%@=.-::-=-----------------
----------: @@%***#%@@@@@@@@@@@@@%##**#%%%%%%#**##%##%%@@#%@+:=-----------------
----------- %@%*##@@@@##@@#*###*+***+=+**+==+*#%@%#=+%%%@@@@#.=-----------------
---------:. =@#*###%*+*####%*+==++++=--+++*+===++***#%%#%@@@.:------------------
--------.=*++%%*#*#%*-=*###+==+++*+++===+***+===+*###%%#%@@* -------------------
-------:=@@@%*%##*##%*++++==+=++***+=-=--+****+++**#%%%%%@@+ -------------------
--------:@@%@@%########****+++*#*=+-      -+*%%#*+*%%%%%@@@+ -------------------
--------: #@@@%#########*+++**##==++++++#%@@@%###*#%%%%%@@@-.-------=====-------
---------: *@@@@##%%%#%##*+**#**%@@@@@@@@@@%#+=++*#%%%%%@@@ :--------===--------
----------: @@%@%%%%%%%%%##***+=+**###%%#******#*+*#%%%%@+ :--------------------
-----------..@@@@@%%#%##%%#*+++###*+++++=+****+*%%##%%%%@+ ---------------------
------------..@@@%@%%#######*#%%++*#%%##*%@@@@@@@@@%#%%@@::---------------------
-------------..: .@@%%#######%%#@@@@@@@@@@@@@@@@@@@@%%%@# ----------------------
---------------::.+@@%%#####%%%@@%%#+++*+=-::--=%@@@@@@% :------------==--------
------------------ .@@@%##%%%%%%#+--:::-::-==+#@@@@@@@@*.------------====-------
-------------------: +@@@@%%%%@@@@@@%%%@@@@@@@@@@@@@@#*%::-----------===--------
--------------------:.*#@@@@@@@@@@@@@@@@@@%%%%#%@@@@*+*@-:-----------===--------
---------------------:**+#%@@@@@@@%***+=-===*#%%@@%****%=:----------====--------
------------------==-:-##**##%@@@@@%%%%%%##@@@@@@%*****%*.------------==--------
--=--------------===-.-*#%*###*#%@@@@@@@@@@@@@@@#*##***#%-:==---------=---------
--==------------==-::+#++%#**%%**##%%@@@@@@@@@@#*#%#****%%::--------------------
-===----------=--::-*#*++#@#**%%###%%###%%@%@@%**%#*****#%#.::::---=------------
-===------=--:::-=+#**+*#%%%%#*#%##%@@@@@%%%%%**####*****###*++=---=+++====-----
--==--==--::-=+*###**+*%%%%%###**#%%##*######****##%#*******#####%=  :-==+++=::-
--===+++-+*####******#%%%%%#####**##########**######%#***********%#         +#=-
++++=:.  @@#*******#%%%%#%%%%%%#**##*##*###***##%%%####**********%+          %@#
=:       :%@#################%%#**##########**##%%#####********#%@.           #%
           *@%#####*#*******#%%#**#####*####**##%%##**********##@+            -@
            =@%####***##***###%##*#####*####**##%##****#**+***#%+              @
             -%%****####***######*##########**#####***#####%@@@+               +
              .#@%##############***#########**##########%%@@@#:
               :#@@%%%###%###*****#########***###########%%#+.
                 -*###########******######********###*****=.
```

>*Carl "CJ" Johnson — rendered from his in-game portrait.*
A small Windows app that finishes the last few items of your *GTA
San Andreas: Definitive Edition* save so you can unlock the **100% completion**
achievement without replaying a long game.

Tick a checkbox, save, done.

## Download

Grab **`GTA-SA-DE-Save-Editor.exe`** from the
[latest release](https://github.com/Haddy18/sa-de-save-editor/releases/latest)
and double-click it — no installation, no dependencies.

## Project status

This is a fan-made, community project and it still has **known limitations
and bugs**. Coverage of mission and side-mission flags is not complete for
every playthrough, some custom or modded saves may fail to load, and the
achievement preparation is best-effort rather than guaranteed. The editor
writes into your save file, so **always keep a backup** before pressing
Save. It is provided as is, without warranty of any kind.

## Related projects

Same family, other two games:

- [GTA III: Definitive Edition — 100% Save Editor](https://github.com/Haddy18/gta3-de-save-editor)
- [GTA Vice City: Definitive Edition — 100% Save Editor](https://github.com/Haddy18/vc-de-save-editor)

## How to use

1. **Back up your save.** It lives in
   `Documents\Rockstar Games\GTA San Andreas Definitive Edition\Profiles\<PROFILE>\GTASAsf1.sav`.
2. Open the app and press **Open .sav...**
3. Tick whatever your save is still missing: story missions, schools, races and challenges, gym lessons, courier and vehicle missions, stadium events, vehicle exports, safe houses and assets, gang tags, snapshots, horseshoes, oysters and unique stunt jumps.
4. The counters at the bottom update live: **Progress x/187** and
   **Missions x/100** are the real numbers the game uses for 100%.
5. Press **Save**. The save is written with a valid checksum, so the
   game loads it without complaining.

If the Rockstar launcher reports a cloud-sync conflict, pick **Local** —
that's normal for any edited save.

You can verify the result yourself by uploading the file to
[GTASnP](https://gtasnp.com) — everything should show green.

## Notes

- Works with any slot (`GTASAsf1.sav`, `GTASAsf2.sav`, …) and finds
  everything by structure, so it isn't tied to one specific playthrough.
- **Story missions are stored as contact counters, not one flag per
  mission.** Each mission checkbox reads and writes the counter of its
  contact: the game launches mission *n+1* when
  `FLAG_<CONTACT>_MISSION_COUNTER` equals *n*, which is where the
  thresholds in the checklist come from. Ticking a mission raises the
  counter to that threshold; unticking one rolls it back. Counters only
  ever move in that direction, so the game's own state is never
  contradicted.
- The counters are monotonic by design (some of them count past the last
  mission of the contact, e.g. the riot counter ends at 5). A save that
  already has a higher value keeps it; the editor only rewrites a counter
  when the box you changed implies a different value.
- **Percentage is moved by the difference, not recomputed.** Only the part
  of the checklist that is pinned to a real global is modelled, so the
  stored `RETURN_PROGRESS_PERCENTAGE` is adjusted by the points you changed
  instead of being overwritten from scratch. A 99.4% save stays at 99.4%
  until you tick something.
- Two contacts are shown as a single row because their internal mission
  numbering could not be pinned to individual titles from the scripts:
  the Badlands set (Badlands / Wu Zi Mu / Farewell, My Love) and the San
  Fierro syndicate chain. Their row edits the real counter directly.
- Saving runs a byte guard: if anything other than the globals the editor
  wrote changed, it refuses to write the file and tells you the offset.
- Single-player only. It edits your local save file; it does not touch
  online services. Still — always keep a backup.
- Missing a feature or found a bug? See [Contributing](#contributing).

## Contributing

This project is open to improvements — bug reports, fixes, new features and
forks are all welcome:

- **Found a bug?** Open an
  [issue](https://github.com/Haddy18/sa-de-save-editor/issues) with the
  game version, the save slot and what you expected to happen.
  Attaching a save that reproduces it (or the relevant offsets) helps
  a lot.
- **Want to fix it?** Fork the repository, make the change and send a **pull
  request**. Small, focused PRs are the easiest to review.
- **Forking is fine.** Derivative tools, translations and patches are
  welcome; a link back to this repository is appreciated.
- **No need to ask first.** There is no CLA and no fixed roadmap — the
  project moves at the pace of whoever has time and interest.

Testing a save from a different playthrough and reporting whether it loads
correctly is already a useful contribution.

## For developers

The whole editor is a single standard-library Python file:

```
python sa_save_editor.py            # GUI
python sa_save_editor.py --selftest # 32 checks against real saves
```

Releases are built automatically by GitHub Actions when a release is
published (PyInstaller, Windows).
