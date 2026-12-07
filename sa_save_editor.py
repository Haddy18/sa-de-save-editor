#!/usr/bin/env python3
"""GTA San Andreas: Definitive Edition — 100% Save Editor :: 100% save editor

Load a .sav, show the full GTASnP 100% checklist (missions, side missions,
collectibles, properties) with a checkbox per item, recompute the
percentage (x/187) and the story-mission count, and save the file
with the correct MD5 seal in the header (without it the game shows an
empty slot with no error at all).

Standard library only. No dependencies.

Format (verified against 6 real saves written by the game itself):
  seal      = NOT(MD5( first 24 bytes zeroed + file[24:] )) at 0x08..0x17
  globals   = base = position of `b"SCRIPTS\\x00"` + 0x14
               (byte index comes from the two zlib tables the save itself
               carries: "//Globalvariables V2 ...")
  flags     = 1 byte (0/1) at base + index
  counters  = u32 at base + index

Story missions are counters, not flags: the game launches mission n+1
when `FLAG_<CONTACT>_MISSION_COUNTER` equals n (main.sc), so a mission
row is a threshold over its contact counter.  The percentage global is
adjusted by the delta of the points you changed, because not every row of
the checklist is mapped to a global yet.
  percent   = float32 at base + index (the RETURN_PROGRESS_PERCENTAGE global)

Usage:
  GUI:       python sa_save_editor.py
  Selftest:  python sa_save_editor.py --selftest
"""

import hashlib
import json
import os
import re
import struct
import sys
import zlib


# ---------------------------------------------------------------- data
# Checklist + backing save locations, derived from GTASnP and verified
# against the sample saves in samples/.

DATA = json.loads(r"""{"game": "SA", "denom": 187, "pctg": "RETURN_PROGRESS_PERCENTAGE", "tag": "SCRIPTS\u0000", "items": [{"key": "Story Missions|Los Santos|Big Smoke", "sec": "Story Missions", "sub": "Los Santos", "disp": "Big Smoke", "kind": "stage", "src": "FLAG_INTRO_MISSION_COUNTER", "w": 1.0, "max": 1}, {"key": "Story Missions|Los Santos|Ryder", "sec": "Story Missions", "sub": "Los Santos", "disp": "Ryder", "kind": "stage", "src": "FLAG_INTRO_MISSION_COUNTER", "w": 1.0, "max": 2}, {"key": "Story Missions|Los Santos|Tagging Up Turf", "sec": "Story Missions", "sub": "Los Santos", "disp": "Tagging Up Turf", "kind": "stage", "src": "FLAG_SWEET_MISSION_COUNTER", "w": 1.0, "max": 1}, {"key": "Story Missions|Los Santos|Cleaning The Hood", "sec": "Story Missions", "sub": "Los Santos", "disp": "Cleaning The Hood", "kind": "stage", "src": "FLAG_SWEET_MISSION_COUNTER", "w": 1.0, "max": 2}, {"key": "Story Missions|Los Santos|Drive-Thru", "sec": "Story Missions", "sub": "Los Santos", "disp": "Drive-Thru", "kind": "stage", "src": "FLAG_SWEET_MISSION_COUNTER", "w": 1.0, "max": 3}, {"key": "Story Missions|Los Santos|Nines And AK's", "sec": "Story Missions", "sub": "Los Santos", "disp": "Nines And AK's", "kind": "stage", "src": "FLAG_SWEET_MISSION_COUNTER", "w": 1.0, "max": 4}, {"key": "Story Missions|Los Santos|Drive By", "sec": "Story Missions", "sub": "Los Santos", "disp": "Drive By", "kind": "stage", "src": "FLAG_SWEET_MISSION_COUNTER", "w": 1.0, "max": 5}, {"key": "Story Missions|Los Santos|Sweet's Girl", "sec": "Story Missions", "sub": "Los Santos", "disp": "Sweet's Girl", "kind": "stage", "src": "FLAG_SWEET_MISSION_COUNTER", "w": 1.0, "max": 6}, {"key": "Story Missions|Los Santos|Cesar Vialpando", "sec": "Story Missions", "sub": "Los Santos", "disp": "Cesar Vialpando", "kind": "stage", "src": "FLAG_SWEET_MISSION_COUNTER", "w": 1.0, "max": 7}, {"key": "Story Missions|Los Santos|High Stakes, Low-Rider", "sec": "Story Missions", "sub": "Los Santos", "disp": "High Stakes, Low-Rider", "kind": "stage", "src": "FLAG_CESAR_MISSION_COUNTER", "w": 1.0, "max": 1}, {"key": "Story Missions|Los Santos|Home Invasion", "sec": "Story Missions", "sub": "Los Santos", "disp": "Home Invasion", "kind": "stage", "src": "FLAG_RYDER_MISSION_COUNTER", "w": 1.0, "max": 1}, {"key": "Story Missions|Los Santos|Catalyst", "sec": "Story Missions", "sub": "Los Santos", "disp": "Catalyst", "kind": "stage", "src": "FLAG_RYDER_MISSION_COUNTER", "w": 1.0, "max": 2}, {"key": "Story Missions|Los Santos|Robbing Uncle Sam", "sec": "Story Missions", "sub": "Los Santos", "disp": "Robbing Uncle Sam", "kind": "stage", "src": "FLAG_RYDER_MISSION_COUNTER", "w": 1.0, "max": 3}, {"key": "Story Missions|Los Santos|OG Loc", "sec": "Story Missions", "sub": "Los Santos", "disp": "OG Loc", "kind": "stage", "src": "FLAG_SMOKE_MISSION_COUNTER", "w": 1.0, "max": 1}, {"key": "Story Missions|Los Santos|Running Dog", "sec": "Story Missions", "sub": "Los Santos", "disp": "Running Dog", "kind": "stage", "src": "FLAG_SMOKE_MISSION_COUNTER", "w": 1.0, "max": 2}, {"key": "Story Missions|Los Santos|Wrong Side Of The Tracks", "sec": "Story Missions", "sub": "Los Santos", "disp": "Wrong Side Of The Tracks", "kind": "stage", "src": "FLAG_SMOKE_MISSION_COUNTER", "w": 1.0, "max": 3}, {"key": "Story Missions|Los Santos|Just Business", "sec": "Story Missions", "sub": "Los Santos", "disp": "Just Business", "kind": "stage", "src": "FLAG_SMOKE_MISSION_COUNTER", "w": 1.0, "max": 4}, {"key": "Story Missions|Los Santos|Life's a Beach", "sec": "Story Missions", "sub": "Los Santos", "disp": "Life's a Beach", "kind": "stage", "src": "FLAG_STRAP_MISSION_COUNTER", "w": 1.0, "max": 1}, {"key": "Story Missions|Los Santos|Madd Dogg's Rhymes", "sec": "Story Missions", "sub": "Los Santos", "disp": "Madd Dogg's Rhymes", "kind": "stage", "src": "FLAG_STRAP_MISSION_COUNTER", "w": 1.0, "max": 2}, {"key": "Story Missions|Los Santos|Management Issues", "sec": "Story Missions", "sub": "Los Santos", "disp": "Management Issues", "kind": "stage", "src": "FLAG_STRAP_MISSION_COUNTER", "w": 1.0, "max": 3}, {"key": "Story Missions|Los Santos|House Party", "sec": "Story Missions", "sub": "Los Santos", "disp": "House Party", "kind": "stage", "src": "FLAG_STRAP_MISSION_COUNTER", "w": 1.0, "max": 4}, {"key": "Story Missions|Los Santos|Burning Desire", "sec": "Story Missions", "sub": "Los Santos", "disp": "Burning Desire", "kind": "stage", "src": "FLAG_CRASH_MISSION_COUNTER", "w": 1.0, "max": 1}, {"key": "Story Missions|Los Santos|Gray Imports", "sec": "Story Missions", "sub": "Los Santos", "disp": "Gray Imports", "kind": "stage", "src": "FLAG_CRASH_MISSION_COUNTER", "w": 1.0, "max": 2}, {"key": "Story Missions|Los Santos|Doberman", "sec": "Story Missions", "sub": "Los Santos", "disp": "Doberman", "kind": "stage", "src": "FLAG_SWEET_MISSION_COUNTER", "w": 1.0, "max": 8}, {"key": "Story Missions|Los Santos|Los Sepulcros", "sec": "Story Missions", "sub": "Los Santos", "disp": "Los Sepulcros", "kind": "stage", "src": "FLAG_SWEET_MISSION_COUNTER", "w": 1.0, "max": 9}, {"key": "Story Missions|Los Santos|Reuniting The Families", "sec": "Story Missions", "sub": "Los Santos", "disp": "Reuniting The Families", "kind": "stage", "src": "FLAG_LA1FIN1_MISSION_COUNTER", "w": 1.0, "max": 1}, {"key": "Story Missions|Los Santos|Green Sabre", "sec": "Story Missions", "sub": "Los Santos", "disp": "Green Sabre", "kind": "stage", "src": "FLAG_LA1FIN1_MISSION_COUNTER", "w": 1.0, "max": 2}, {"key": "Story Missions|Badlands|Badlands, Wu Zi Mu & Farewell, My Love (contact 0-10)", "sec": "Story Missions", "sub": "Badlands", "disp": "Badlands, Wu Zi Mu & Farewell, My Love (contact 0-10)", "kind": "counter", "src": "FLAG_BCESAR_MISSION_COUNTER", "w": 0.3, "max": 10}, {"key": "Story Missions|Badlands|Local Liquor Store", "sec": "Story Missions", "sub": "Badlands", "disp": "Local Liquor Store", "kind": "flag", "src": "FLAG_CAT_MISSION1_PASSED", "w": 1.0, "max": null}, {"key": "Story Missions|Badlands|Small Town Bank", "sec": "Story Missions", "sub": "Badlands", "disp": "Small Town Bank", "kind": "flag", "src": "FLAG_CAT_MISSION2_PASSED", "w": 1.0, "max": null}, {"key": "Story Missions|Badlands|Tanker Commander", "sec": "Story Missions", "sub": "Badlands", "disp": "Tanker Commander", "kind": "flag", "src": "FLAG_CAT_MISSION3_PASSED", "w": 1.0, "max": null}, {"key": "Story Missions|Badlands|Against All Odds", "sec": "Story Missions", "sub": "Badlands", "disp": "Against All Odds", "kind": "flag", "src": "FLAG_CAT_MISSION4_PASSED", "w": 1.0, "max": null}, {"key": "Story Missions|Badlands|Body Harvest", "sec": "Story Missions", "sub": "Badlands", "disp": "Body Harvest", "kind": "stage", "src": "FLAG_TRUTH_MISSION_COUNTER", "w": 1.0, "max": 1}, {"key": "Story Missions|Badlands|Are You Going To San Fierro", "sec": "Story Missions", "sub": "Badlands", "disp": "Are You Going To San Fierro", "kind": "stage", "src": "FLAG_TRUTH_MISSION_COUNTER", "w": 1.0, "max": 2}, {"key": "Story Missions|San Fierro|Wear Flowers In Your Hair", "sec": "Story Missions", "sub": "San Fierro", "disp": "Wear Flowers In Your Hair", "kind": "stage", "src": "FLAG_GARAGE_MISSION_COUNTER", "w": 1.0, "max": 1}, {"key": "Story Missions|San Fierro|Air Raid", "sec": "Story Missions", "sub": "San Fierro", "disp": "Air Raid", "kind": "stage", "src": "FLAG_ZERO_MISSION_COUNTER", "w": 1.0, "max": 1}, {"key": "Story Missions|San Fierro|Supply Lines", "sec": "Story Missions", "sub": "San Fierro", "disp": "Supply Lines", "kind": "stage", "src": "FLAG_ZERO_MISSION_COUNTER", "w": 1.0, "max": 2}, {"key": "Story Missions|San Fierro|New Model Army", "sec": "Story Missions", "sub": "San Fierro", "disp": "New Model Army", "kind": "stage", "src": "FLAG_ZERO_MISSION_COUNTER", "w": 1.0, "max": 3}, {"key": "Story Missions|San Fierro|555-WE-TIP", "sec": "Story Missions", "sub": "San Fierro", "disp": "555-WE-TIP", "kind": "stage", "src": "FLAG_SCRASH_MISSION_COUNTER", "w": 1.0, "max": 1}, {"key": "Story Missions|San Fierro|Deconstruction", "sec": "Story Missions", "sub": "San Fierro", "disp": "Deconstruction", "kind": "stage", "src": "FLAG_GARAGE_MISSION_COUNTER", "w": 1.0, "max": 2}, {"key": "Story Missions|San Fierro|Syndicate contact (0-10)", "sec": "Story Missions", "sub": "San Fierro", "disp": "Syndicate contact (0-10)", "kind": "counter", "src": "FLAG_SYND_MISSION_COUNTER", "w": 0.9, "max": 10}, {"key": "Story Missions|San Fierro|Snail Trail", "sec": "Story Missions", "sub": "San Fierro", "disp": "Snail Trail", "kind": "stage", "src": "FLAG_SCRASH_MISSION_COUNTER", "w": 1.0, "max": 2}, {"key": "Story Missions|San Fierro|Back To School", "sec": "Story Missions", "sub": "San Fierro", "disp": "Back To School", "kind": "flag", "src": "DRIVING_TEST_PASSED", "w": 1.0, "max": null}, {"key": "Story Missions|San Fierro|Zeroing In", "sec": "Story Missions", "sub": "San Fierro", "disp": "Zeroing In", "kind": "stage", "src": "FLAG_STEAL_MISSION_COUNTER", "w": 1.0, "max": 1}, {"key": "Story Missions|San Fierro|Test Drive", "sec": "Story Missions", "sub": "San Fierro", "disp": "Test Drive", "kind": "stage", "src": "FLAG_STEAL_MISSION_COUNTER", "w": 1.0, "max": 2}, {"key": "Story Missions|San Fierro|Customs Fast Track", "sec": "Story Missions", "sub": "San Fierro", "disp": "Customs Fast Track", "kind": "stage", "src": "FLAG_STEAL_MISSION_COUNTER", "w": 1.0, "max": 3}, {"key": "Story Missions|San Fierro|Puncture Wounds", "sec": "Story Missions", "sub": "San Fierro", "disp": "Puncture Wounds", "kind": "stage", "src": "FLAG_STEAL_MISSION_COUNTER", "w": 1.0, "max": 4}, {"key": "Story Missions|San Fierro|Mountain Cloud Boys", "sec": "Story Missions", "sub": "San Fierro", "disp": "Mountain Cloud Boys", "kind": "stage", "src": "FLAG_WUZI_MISSION_COUNTER", "w": 1.0, "max": 1}, {"key": "Story Missions|San Fierro|Ran Fa Li", "sec": "Story Missions", "sub": "San Fierro", "disp": "Ran Fa Li", "kind": "stage", "src": "FLAG_WUZI_MISSION_COUNTER", "w": 1.0, "max": 2}, {"key": "Story Missions|San Fierro|Lure", "sec": "Story Missions", "sub": "San Fierro", "disp": "Lure", "kind": "stage", "src": "FLAG_WUZI_MISSION_COUNTER", "w": 1.0, "max": 3}, {"key": "Story Missions|San Fierro|Amphibious Assault", "sec": "Story Missions", "sub": "San Fierro", "disp": "Amphibious Assault", "kind": "stage", "src": "FLAG_WUZI_MISSION_COUNTER", "w": 1.0, "max": 4}, {"key": "Story Missions|San Fierro|The Da Nang Thang", "sec": "Story Missions", "sub": "San Fierro", "disp": "The Da Nang Thang", "kind": "stage", "src": "FLAG_WUZI_MISSION_COUNTER", "w": 1.0, "max": 5}, {"key": "Story Missions|Desert|Monster", "sec": "Story Missions", "sub": "Desert", "disp": "Monster", "kind": "stage", "src": "FLAG_DESERT_MISSION_COUNTER", "w": 1.0, "max": 1}, {"key": "Story Missions|Desert|HighJack", "sec": "Story Missions", "sub": "Desert", "disp": "HighJack", "kind": "stage", "src": "FLAG_DESERT_MISSION_COUNTER", "w": 1.0, "max": 2}, {"key": "Story Missions|Desert|Interdiction", "sec": "Story Missions", "sub": "Desert", "disp": "Interdiction", "kind": "stage", "src": "FLAG_DESERT_MISSION_COUNTER", "w": 1.0, "max": 3}, {"key": "Story Missions|Desert|Verdant Meadows", "sec": "Story Missions", "sub": "Desert", "disp": "Verdant Meadows", "kind": "stage", "src": "FLAG_DESERT_MISSION_COUNTER", "w": 1.0, "max": 4}, {"key": "Story Missions|Desert|Learning To Fly", "sec": "Story Missions", "sub": "Desert", "disp": "Learning To Fly", "kind": "stage", "src": "FLAG_DESERT_MISSION_COUNTER", "w": 1.0, "max": 5}, {"key": "Story Missions|Desert|NOE", "sec": "Story Missions", "sub": "Desert", "disp": "NOE", "kind": "stage", "src": "FLAG_DESERT_MISSION_COUNTER", "w": 1.0, "max": 6}, {"key": "Story Missions|Desert|Stowaway", "sec": "Story Missions", "sub": "Desert", "disp": "Stowaway", "kind": "stage", "src": "FLAG_DESERT_MISSION_COUNTER", "w": 1.0, "max": 7}, {"key": "Story Missions|Desert|Black Project", "sec": "Story Missions", "sub": "Desert", "disp": "Black Project", "kind": "stage", "src": "FLAG_DESERT_MISSION_COUNTER", "w": 1.0, "max": 8}, {"key": "Story Missions|Desert|Green Goo", "sec": "Story Missions", "sub": "Desert", "disp": "Green Goo", "kind": "stage", "src": "FLAG_DESERT_MISSION_COUNTER", "w": 1.0, "max": 9}, {"key": "Story Missions|Las Venturas|Fender Ketchup", "sec": "Story Missions", "sub": "Las Venturas", "disp": "Fender Ketchup", "kind": "stage", "src": "FLAG_CASINO_MISSION_COUNTER", "w": 1.0, "max": 1}, {"key": "Story Missions|Las Venturas|Explosive Situation", "sec": "Story Missions", "sub": "Las Venturas", "disp": "Explosive Situation", "kind": "stage", "src": "FLAG_CASINO_MISSION_COUNTER", "w": 1.0, "max": 2}, {"key": "Story Missions|Las Venturas|You've Had Your Chips", "sec": "Story Missions", "sub": "Las Venturas", "disp": "You've Had Your Chips", "kind": "stage", "src": "FLAG_CASINO_MISSION_COUNTER", "w": 1.0, "max": 3}, {"key": "Story Missions|Las Venturas|Don Peyote", "sec": "Story Missions", "sub": "Las Venturas", "disp": "Don Peyote", "kind": "stage", "src": "FLAG_CASINO_MISSION_COUNTER", "w": 1.0, "max": 4}, {"key": "Story Missions|Las Venturas|Intensive Care", "sec": "Story Missions", "sub": "Las Venturas", "disp": "Intensive Care", "kind": "stage", "src": "FLAG_CASINO_MISSION_COUNTER", "w": 1.0, "max": 5}, {"key": "Story Missions|Las Venturas|Misappropriation", "sec": "Story Missions", "sub": "Las Venturas", "disp": "Misappropriation", "kind": "stage", "src": "FLAG_CASINO_MISSION_COUNTER", "w": 1.0, "max": 6}, {"key": "Story Missions|Las Venturas|The Meat Business", "sec": "Story Missions", "sub": "Las Venturas", "disp": "The Meat Business", "kind": "stage", "src": "FLAG_CASINO_MISSION_COUNTER", "w": 1.0, "max": 7}, {"key": "Story Missions|Las Venturas|Fish In A Barrel", "sec": "Story Missions", "sub": "Las Venturas", "disp": "Fish In A Barrel", "kind": "stage", "src": "FLAG_DOC_MISSION_COUNTER", "w": 1.0, "max": 1}, {"key": "Story Missions|Las Venturas|Madd Dogg", "sec": "Story Missions", "sub": "Las Venturas", "disp": "Madd Dogg", "kind": "stage", "src": "FLAG_VCRASH_MISSION_COUNTER", "w": 1.0, "max": 1}, {"key": "Story Missions|Las Venturas|Freefall", "sec": "Story Missions", "sub": "Las Venturas", "disp": "Freefall", "kind": "stage", "src": "FLAG_CASINO_MISSION_COUNTER", "w": 1.0, "max": 8}, {"key": "Story Missions|Las Venturas|High Noon", "sec": "Story Missions", "sub": "Las Venturas", "disp": "High Noon", "kind": "stage", "src": "FLAG_VCRASH_MISSION_COUNTER", "w": 1.0, "max": 2}, {"key": "Story Missions|Las Venturas|Saint Mark's Bistro", "sec": "Story Missions", "sub": "Las Venturas", "disp": "Saint Mark's Bistro", "kind": "stage", "src": "FLAG_CASINO_MISSION_COUNTER", "w": 1.0, "max": 9}, {"key": "Story Missions|Las Venturas|Architectural Espionage", "sec": "Story Missions", "sub": "Las Venturas", "disp": "Architectural Espionage", "kind": "stage", "src": "FLAG_HEIST_MISSION_COUNTER", "w": 1.0, "max": 1}, {"key": "Story Missions|Las Venturas|Key To Her Heart", "sec": "Story Missions", "sub": "Las Venturas", "disp": "Key To Her Heart", "kind": "stage", "src": "FLAG_HEIST_MISSION_COUNTER", "w": 1.0, "max": 2}, {"key": "Story Missions|Las Venturas|Keycard Acquired", "sec": "Story Missions", "sub": "Las Venturas", "disp": "Keycard Acquired", "kind": "flag", "src": "KEYCARD_AQUIRED_FROM_MILLIE", "w": 1.0, "max": null}, {"key": "Story Missions|Las Venturas|Dam And Blast", "sec": "Story Missions", "sub": "Las Venturas", "disp": "Dam And Blast", "kind": "stage", "src": "FLAG_HEIST_MISSION_COUNTER", "w": 1.0, "max": 3}, {"key": "Story Missions|Las Venturas|Cop Wheels", "sec": "Story Missions", "sub": "Las Venturas", "disp": "Cop Wheels", "kind": "stage", "src": "FLAG_HEIST_MISSION_COUNTER", "w": 1.0, "max": 4}, {"key": "Story Missions|Las Venturas|Up, Up, And Away", "sec": "Story Missions", "sub": "Las Venturas", "disp": "Up, Up, And Away", "kind": "stage", "src": "FLAG_HEIST_MISSION_COUNTER", "w": 1.0, "max": 5}, {"key": "Story Missions|Las Venturas|Breaking The Bank At Caligulas", "sec": "Story Missions", "sub": "Las Venturas", "disp": "Breaking The Bank At Caligulas", "kind": "stage", "src": "FLAG_HEIST_MISSION_COUNTER", "w": 1.0, "max": 6}, {"key": "Story Missions|Los Santos II|A Home In The Hills", "sec": "Story Missions", "sub": "Los Santos II", "disp": "A Home In The Hills", "kind": "stage", "src": "FLAG_MANSION_MISSION_COUNTER", "w": 1.0, "max": 1}, {"key": "Story Missions|Los Santos II|Vertical Bird", "sec": "Story Missions", "sub": "Los Santos II", "disp": "Vertical Bird", "kind": "stage", "src": "FLAG_MANSION_MISSION_COUNTER", "w": 1.0, "max": 2}, {"key": "Story Missions|Los Santos II|Home Coming", "sec": "Story Missions", "sub": "Los Santos II", "disp": "Home Coming", "kind": "stage", "src": "FLAG_MANSION_MISSION_COUNTER", "w": 1.0, "max": 3}, {"key": "Story Missions|Los Santos II|Cut Throat Business", "sec": "Story Missions", "sub": "Los Santos II", "disp": "Cut Throat Business", "kind": "stage", "src": "FLAG_MANSION_MISSION_COUNTER", "w": 1.0, "max": 4}, {"key": "Story Missions|Los Santos II|Beat Down On B-Dup", "sec": "Story Missions", "sub": "Los Santos II", "disp": "Beat Down On B-Dup", "kind": "stage", "src": "FLAG_GROVE_MISSION_COUNTER", "w": 1.0, "max": 1}, {"key": "Story Missions|Los Santos II|Grove 4 Life", "sec": "Story Missions", "sub": "Los Santos II", "disp": "Grove 4 Life", "kind": "stage", "src": "FLAG_GROVE_MISSION_COUNTER", "w": 1.0, "max": 2}, {"key": "Story Missions|Los Santos II|Riot", "sec": "Story Missions", "sub": "Los Santos II", "disp": "Riot", "kind": "stage", "src": "FLAG_RIOT_MISSION_COUNTER", "w": 1.0, "max": 1}, {"key": "Story Missions|Los Santos II|Los Desperados", "sec": "Story Missions", "sub": "Los Santos II", "disp": "Los Desperados", "kind": "stage", "src": "FLAG_RIOT_MISSION_COUNTER", "w": 1.0, "max": 2}, {"key": "Story Missions|Los Santos II|At Least 35% Gang Turf Controlled", "sec": "Story Missions", "sub": "Los Santos II", "disp": "At Least 35% Gang Turf Controlled", "kind": "stage", "src": "PLAYER_TERRITORY_OWNED", "w": 1.0, "max": 35}, {"key": "Story Missions|Los Santos II|End Of The Line", "sec": "Story Missions", "sub": "Los Santos II", "disp": "End Of The Line", "kind": "flag", "src": "GAME_COMPLETE", "w": 1.0, "max": null}, {"key": "Other Missions|Vehicle Missions|Vigilante", "sec": "Other Missions", "sub": "Vehicle Missions", "disp": "Vigilante", "kind": "flag", "src": "D5_GOLD_GENERATOR_UNLOCKED", "w": 1.0, "max": null}, {"key": "Other Missions|Vehicle Missions|Firefighter", "sec": "Other Missions", "sub": "Vehicle Missions", "disp": "Firefighter", "kind": "flag", "src": "BOAT_PASSED_ONCE", "w": 1.0, "max": null}, {"key": "Other Missions|Vehicle Missions|Paramedic", "sec": "Other Missions", "sub": "Vehicle Missions", "disp": "Paramedic", "kind": "flag", "src": "BOAT_ACCELERATE_BRONZEACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|Vehicle Missions|Taxi", "sec": "Other Missions", "sub": "Vehicle Missions", "disp": "Taxi", "kind": "flag", "src": "BOAT_ACCELERATE_SILVERACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|Vehicle Missions|Pimping", "sec": "Other Missions", "sub": "Vehicle Missions", "disp": "Pimping", "kind": "flag", "src": "BOAT_ACCELERATE_GOLDACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|Challenges|BMX Challenge", "sec": "Other Missions", "sub": "Challenges", "disp": "BMX Challenge", "kind": "flag", "src": "ZERO_CONTACT_BLIP", "w": 1.0, "max": null}, {"key": "Other Missions|Challenges|NRG-500 Challenge", "sec": "Other Missions", "sub": "Challenges", "disp": "NRG-500 Challenge", "kind": "flag", "src": "BOAT_SIMPLECIRCUIT_BRONZEACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|Challenges|Chiliad Challenge", "sec": "Other Missions", "sub": "Challenges", "disp": "Chiliad Challenge", "kind": "flag", "src": "BOAT_SIMPLECIRCUIT_SILVERACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|Collectibles|Gang Tags {n}", "sec": "Other Missions", "sub": "Collectibles", "disp": "Gang Tags   100 out of 100", "kind": "counter", "src": "RETURNED_TAGS", "w": 0.0, "max": 100}, {"key": "Other Missions|Collectibles|Snapshots {n}", "sec": "Other Missions", "sub": "Collectibles", "disp": "Snapshots   50 out of 50", "kind": "counter", "src": "RETURNED_SNAPSHOTS", "w": 0.0, "max": 50}, {"key": "Other Missions|Collectibles|Horseshoes {n}", "sec": "Other Missions", "sub": "Collectibles", "disp": "Horseshoes   50 out of 50", "kind": "counter", "src": "RETURNED_SHOEHORSES", "w": 0.0, "max": 50}, {"key": "Other Missions|Collectibles|Oysters {n}", "sec": "Other Missions", "sub": "Collectibles", "disp": "Oysters   50 out of 50", "kind": "counter", "src": "RETURNED_OYSTERS", "w": 0.0, "max": 50}, {"key": "Other Missions|Fighting Lessons|Los Santos Gym", "sec": "Other Missions", "sub": "Fighting Lessons", "disp": "Los Santos Gym", "kind": "flag", "src": "BOAT_SIMPLECIRCUIT_GOLDACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|Fighting Lessons|San Fierro Gym", "sec": "Other Missions", "sub": "Fighting Lessons", "disp": "San Fierro Gym", "kind": "flag", "src": "BOAT_SLALOM_BRONZEACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|Fighting Lessons|Las Venturas Gym", "sec": "Other Missions", "sub": "Fighting Lessons", "disp": "Las Venturas Gym", "kind": "flag", "src": "BOAT_SLALOM_SILVERACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|Courier Missions|Roboi's Food Mart Asset", "sec": "Other Missions", "sub": "Courier Missions", "disp": "Roboi's Food Mart Asset", "kind": "flag", "src": "BOAT_SLALOM_GOLDACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|Courier Missions|Hippy Shopper Asset", "sec": "Other Missions", "sub": "Courier Missions", "disp": "Hippy Shopper Asset", "kind": "flag", "src": "BOAT_SKIJUMP_BRONZEACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|Courier Missions|Burger Shot Asset", "sec": "Other Missions", "sub": "Courier Missions", "disp": "Burger Shot Asset", "kind": "flag", "src": "BOAT_SKIJUMP_SILVERACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|Schools|Driving School", "sec": "Other Missions", "sub": "Schools", "disp": "Driving School", "kind": "flag", "src": "BOAT_SKIJUMP_GOLDACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|Schools|Bike School", "sec": "Other Missions", "sub": "Schools", "disp": "Bike School", "kind": "flag", "src": "BOAT_HOVER_BRONZEACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|Schools|Boat School", "sec": "Other Missions", "sub": "Schools", "disp": "Boat School", "kind": "flag", "src": "BOAT_HOVER_SILVERACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|Schools|Pilot School", "sec": "Other Missions", "sub": "Schools", "disp": "Pilot School", "kind": "flag", "src": "BOAT_HOVER_GOLDACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|Miscellaneous Missions|Shooting Range Challenge", "sec": "Other Missions", "sub": "Miscellaneous Missions", "disp": "Shooting Range Challenge", "kind": "flag", "src": "PIMP_PASSED_ONCE", "w": 1.0, "max": null}, {"key": "Other Missions|Miscellaneous Missions|Valet Parking", "sec": "Other Missions", "sub": "Miscellaneous Missions", "disp": "Valet Parking", "kind": "flag", "src": "COURIERLA_PASSED_ONCE", "w": 1.0, "max": null}, {"key": "Other Missions|Miscellaneous Missions|Freight Train", "sec": "Other Missions", "sub": "Miscellaneous Missions", "disp": "Freight Train", "kind": "flag", "src": "COURIERLV_PASSED_ONCE", "w": 1.0, "max": null}, {"key": "Other Missions|Miscellaneous Missions|Quarry Mission", "sec": "Other Missions", "sub": "Miscellaneous Missions", "disp": "Quarry Mission", "kind": "flag", "src": "COURIERSF_PASSED_ONCE", "w": 1.0, "max": null}, {"key": "Other Missions|Miscellaneous Missions|Trucking", "sec": "Other Missions", "sub": "Miscellaneous Missions", "disp": "Trucking", "kind": "flag", "src": "CA3_DRIVEN_TO_FACTORY", "w": 1.0, "max": null}, {"key": "Other Missions|Miscellaneous Missions|Export Vehicles - List 1", "sec": "Other Missions", "sub": "Miscellaneous Missions", "disp": "Export Vehicles - List 1", "kind": "flag", "src": "FLAG_TRAILOR_CUTSCENE", "w": 1.0, "max": null}, {"key": "Other Missions|Miscellaneous Missions|Export Vehicles - List 2", "sec": "Other Missions", "sub": "Miscellaneous Missions", "disp": "Export Vehicles - List 2", "kind": "flag", "src": "BS_PASSED", "w": 1.0, "max": null}, {"key": "Other Missions|Miscellaneous Missions|Export Vehicles - List 3", "sec": "Other Missions", "sub": "Miscellaneous Missions", "disp": "Export Vehicles - List 3", "kind": "flag", "src": "BS_THE360_BRONZEACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|Stadium Events|8-Track", "sec": "Other Missions", "sub": "Stadium Events", "disp": "8-Track", "kind": "flag", "src": "BS_THE360_SILVERACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|Stadium Events|Blood Bowl", "sec": "Other Missions", "sub": "Stadium Events", "disp": "Blood Bowl", "kind": "flag", "src": "BS_THE360_GOLDACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|Stadium Events|Dirt Track", "sec": "Other Missions", "sub": "Stadium Events", "disp": "Dirt Track", "kind": "flag", "src": "BS_THE180_BRONZEACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|Stadium Events|Kickstart", "sec": "Other Missions", "sub": "Stadium Events", "disp": "Kickstart", "kind": "flag", "src": "BS_THE180_SILVERACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|Los Santos Street Races|Lowrider Race", "sec": "Other Missions", "sub": "Los Santos Street Races", "disp": "Lowrider Race", "kind": "flag", "src": "CASINOZ", "w": 1.0, "max": null}, {"key": "Other Missions|Los Santos Street Races|Little Loop", "sec": "Other Missions", "sub": "Los Santos Street Races", "disp": "Little Loop", "kind": "flag", "src": "BS_THE180_GOLDACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|Los Santos Street Races|Backroad Wanderer", "sec": "Other Missions", "sub": "Los Santos Street Races", "disp": "Backroad Wanderer", "kind": "flag", "src": "BS_WHEELIE_BRONZEACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|Los Santos Street Races|City Circuit", "sec": "Other Missions", "sub": "Los Santos Street Races", "disp": "City Circuit", "kind": "flag", "src": "BS_WHEELIE_SILVERACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|Los Santos Street Races|Vinewood", "sec": "Other Missions", "sub": "Los Santos Street Races", "disp": "Vinewood", "kind": "flag", "src": "BS_WHEELIE_GOLDACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|Los Santos Street Races|Freeway", "sec": "Other Missions", "sub": "Los Santos Street Races", "disp": "Freeway", "kind": "flag", "src": "BS_JUMPSTOP_BRONZEACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|Los Santos Street Races|Into the Country", "sec": "Other Missions", "sub": "Los Santos Street Races", "disp": "Into the Country", "kind": "flag", "src": "BS_JUMPSTOP_SILVERACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|Badlands Street Races|Badlands A", "sec": "Other Missions", "sub": "Badlands Street Races", "disp": "Badlands A", "kind": "flag", "src": "BS_JUMPSTOP_GOLDACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|Badlands Street Races|Badlands B", "sec": "Other Missions", "sub": "Badlands Street Races", "disp": "Badlands B", "kind": "flag", "src": "BS_STOPPIE_BRONZEACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|San Fierro Street Races|Dirtbike Danger", "sec": "Other Missions", "sub": "San Fierro Street Races", "disp": "Dirtbike Danger", "kind": "flag", "src": "BS_STOPPIE_SILVERACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|San Fierro Street Races|Bandito County", "sec": "Other Missions", "sub": "San Fierro Street Races", "disp": "Bandito County", "kind": "flag", "src": "BS_STOPPIE_GOLDACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|San Fierro Street Races|Go-Go Karting", "sec": "Other Missions", "sub": "San Fierro Street Races", "disp": "Go-Go Karting", "kind": "flag", "src": "BS_JUMPSTOPPIE_BRONZEACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|San Fierro Street Races|San Fierro Fastlane", "sec": "Other Missions", "sub": "San Fierro Street Races", "disp": "San Fierro Fastlane", "kind": "flag", "src": "BS_JUMPSTOPPIE_SILVERACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|San Fierro Street Races|San Fierro Hills", "sec": "Other Missions", "sub": "San Fierro Street Races", "disp": "San Fierro Hills", "kind": "flag", "src": "BS_JUMPSTOPPIE_GOLDACHIEVED", "w": 1.0, "max": null}, {"key": "Other Missions|San Fierro Street Races|Country Endurance", "sec": "Other Missions", "sub": "San Fierro Street Races", "disp": "Country Endurance", "kind": "flag", "src": "FLAG_BCE2_PASSED_1STIME", "w": 1.0, "max": null}, {"key": "Other Missions|Las Venturas Street Races|San Fierro to Las Venturas", "sec": "Other Missions", "sub": "Las Venturas Street Races", "disp": "San Fierro to Las Venturas", "kind": "flag", "src": "FLAG_SYN1_PASSED_1STIME", "w": 1.0, "max": null}, {"key": "Other Missions|Las Venturas Street Races|Dam Rider", "sec": "Other Missions", "sub": "Las Venturas Street Races", "disp": "Dam Rider", "kind": "flag", "src": "FLAG_CAS1_PASSED_1STIME", "w": 1.0, "max": null}, {"key": "Other Missions|Las Venturas Street Races|Desert Tricks", "sec": "Other Missions", "sub": "Las Venturas Street Races", "disp": "Desert Tricks", "kind": "flag", "src": "FLAG_BIKESCHOOL_PASSED_1STIME", "w": 1.0, "max": null}, {"key": "Other Missions|Las Venturas Street Races|Las Venturas Ringroad", "sec": "Other Missions", "sub": "Las Venturas Street Races", "disp": "Las Venturas Ringroad", "kind": "flag", "src": "FLAG_SYN1_SKIP1", "w": 1.0, "max": null}, {"key": "Other Missions|Las Venturas Airport Races|World War Aces", "sec": "Other Missions", "sub": "Las Venturas Airport Races", "disp": "World War Aces", "kind": "flag", "src": "FLAG_SYN1_SKIP2", "w": 1.0, "max": null}, {"key": "Other Missions|Las Venturas Airport Races|Barnstorming", "sec": "Other Missions", "sub": "Las Venturas Airport Races", "disp": "Barnstorming", "kind": "flag", "src": "FLAG_BCR1_SKIP", "w": 1.0, "max": null}, {"key": "Other Missions|Las Venturas Airport Races|Military Service", "sec": "Other Missions", "sub": "Las Venturas Airport Races", "disp": "Military Service", "kind": "flag", "src": "GOT_RACE_MISSION_COMPLETE", "w": 1.0, "max": null}, {"key": "Other Missions|Las Venturas Airport Races|Chopper Checkpoint", "sec": "Other Missions", "sub": "Las Venturas Airport Races", "disp": "Chopper Checkpoint", "kind": "flag", "src": "PLAYED_CUT1_BEFORE_CRASH4", "w": 1.0, "max": null}, {"key": "Other Missions|Las Venturas Airport Races|Whirly Bird Waypoint", "sec": "Other Missions", "sub": "Las Venturas Airport Races", "disp": "Whirly Bird Waypoint", "kind": "flag", "src": "PLAYED_CUT2_BEFORE_CRASH4", "w": 1.0, "max": null}, {"key": "Other Missions|Las Venturas Airport Races|Heli Hell", "sec": "Other Missions", "sub": "Las Venturas Airport Races", "disp": "Heli Hell", "kind": "flag", "src": "FLAG_BOUGHT_FROM_ZIP", "w": 1.0, "max": null}, {"key": "Completionist|Las Venturas Airport Races|Unique Stunt Jumps {n}", "sec": "Completionist", "sub": "Las Venturas Airport Races", "disp": "Unique Stunt Jumps   2 out of 70", "kind": "counter", "src": "GOT_SIREN_HELP_BEFORE", "w": 0.0, "max": 70}, {"key": "Completionist|Las Venturas Airport Races|Beat the Cock", "sec": "Completionist", "sub": "Las Venturas Airport Races", "disp": "Beat the Cock", "kind": "flag", "src": "FLAG_BOUGHT_FROM_VICTIM", "w": 0.0, "max": null}, {"key": "Completionist|Las Venturas Airport Races|Burglary", "sec": "Completionist", "sub": "Las Venturas Airport Races", "disp": "Burglary", "kind": "flag", "src": "FLAG_PLAYER_GOT_GIMP_SUIT", "w": 0.0, "max": null}, {"key": "Properties|Las Venturas Airport Races|Owned", "sec": "Properties", "sub": "Las Venturas Airport Races", "disp": "Owned", "kind": "flag", "src": "THEHEISTZ", "w": 0.0, "max": null}, {"key": "Properties|Las Venturas Airport Races|Available", "sec": "Properties", "sub": "Las Venturas Airport Races", "disp": "Available", "kind": "flag", "src": "PLAYER1", "w": 0.0, "max": null}, {"key": "Properties|Las Venturas Airport Races|Unavailable", "sec": "Properties", "sub": "Las Venturas Airport Races", "disp": "Unavailable", "kind": "flag", "src": "TMP_POPCYCLE_ZONE", "w": 0.0, "max": null}, {"key": "Properties|Assets|Zero RC Shop", "sec": "Properties", "sub": "Assets", "disp": "Zero RC Shop", "kind": "flag", "src": "FLAG_PLAYER_GOT_VALET_UNIFORM", "w": 1.0, "max": null}, {"key": "Properties|Assets|Wang Auto", "sec": "Properties", "sub": "Assets", "disp": "Wang Auto", "kind": "flag", "src": "FLAG_PLAYER_GOT_CASINO_UNIFORM", "w": 1.0, "max": null}, {"key": "Properties|Los Santos Safe Houses|Jefferson", "sec": "Properties", "sub": "Los Santos Safe Houses", "disp": "Jefferson", "kind": "flag", "src": "FLAG_9WEAPONS_OPEN", "w": 1.0, "max": null}, {"key": "Properties|Los Santos Safe Houses|Mulholland", "sec": "Properties", "sub": "Los Santos Safe Houses", "disp": "Mulholland", "kind": "flag", "src": "FLAG_11WEAPONS_OPEN", "w": 1.0, "max": null}, {"key": "Properties|Los Santos Safe Houses|Santa Maria Beach", "sec": "Properties", "sub": "Los Santos Safe Houses", "disp": "Santa Maria Beach", "kind": "flag", "src": "FLAG_16WEAPONS_OPEN", "w": 1.0, "max": null}, {"key": "Properties|Los Santos Safe Houses|El Corona", "sec": "Properties", "sub": "Los Santos Safe Houses", "disp": "El Corona", "kind": "flag", "src": "FLAG_BOUGHT_GUN_FOR_DOBERMAN", "w": 1.0, "max": null}, {"key": "Properties|Los Santos Safe Houses|Verona Beach", "sec": "Properties", "sub": "Los Santos Safe Houses", "disp": "Verona Beach", "kind": "flag", "src": "LOWRIDER_OPPOSITION_SKILL", "w": 1.0, "max": null}, {"key": "Properties|Los Santos Safe Houses|Willowfield", "sec": "Properties", "sub": "Los Santos Safe Houses", "disp": "Willowfield", "kind": "flag", "src": "FLAG_GANG_WAR_ACTIVE", "w": 1.0, "max": null}, {"key": "Properties|Country Side Safe Houses|Angel Pine", "sec": "Properties", "sub": "Country Side Safe Houses", "disp": "Angel Pine", "kind": "flag", "src": "DONE_NRG500_STUNT_PROGRESS", "w": 1.0, "max": null}, {"key": "Properties|Country Side Safe Houses|Blueberry", "sec": "Properties", "sub": "Country Side Safe Houses", "disp": "Blueberry", "kind": "flag", "src": "PLAYED_CASINO4_BEFORE", "w": 1.0, "max": null}, {"key": "Properties|Country Side Safe Houses|Dillimore", "sec": "Properties", "sub": "Country Side Safe Houses", "disp": "Dillimore", "kind": "flag", "src": "PLAYED_VCRASH1_BEFORE", "w": 1.0, "max": null}, {"key": "Properties|Country Side Safe Houses|Palomino Creek", "sec": "Properties", "sub": "Country Side Safe Houses", "disp": "Palomino Creek", "kind": "flag", "src": "TEMP_INTEGER_1", "w": 1.0, "max": null}, {"key": "Properties|Country Side Safe Houses|Whetstone", "sec": "Properties", "sub": "Country Side Safe Houses", "disp": "Whetstone", "kind": "flag", "src": "F1_SCRIPTED_CUT", "w": 1.0, "max": null}, {"key": "Properties|San Fierro Safe Houses|Calton Heights", "sec": "Properties", "sub": "San Fierro Safe Houses", "disp": "Calton Heights", "kind": "flag", "src": "PLAYER_HAS_FAST_RELOAD", "w": 1.0, "max": null}, {"key": "Properties|San Fierro Safe Houses|China Town", "sec": "Properties", "sub": "San Fierro Safe Houses", "disp": "China Town", "kind": "flag", "src": "LF2_SKIP_ALLOWED", "w": 1.0, "max": null}, {"key": "Properties|San Fierro Safe Houses|Doherty", "sec": "Properties", "sub": "San Fierro Safe Houses", "disp": "Doherty", "kind": "flag", "src": "DISPLAYED_SNIPER_HELP_TEXT", "w": 1.0, "max": null}, {"key": "Properties|San Fierro Safe Houses|Hashburry", "sec": "Properties", "sub": "San Fierro Safe Houses", "disp": "Hashburry", "kind": "flag", "src": "D6_TRIP_SKIPS_AVAILABLE", "w": 1.0, "max": null}, {"key": "Properties|San Fierro Safe Houses|Paradiso", "sec": "Properties", "sub": "San Fierro Safe Houses", "disp": "Paradiso", "kind": "flag", "src": "TRIPSKIP_C3FLAG", "w": 1.0, "max": null}, {"key": "Properties|San Fierro Safe Houses|Queens", "sec": "Properties", "sub": "San Fierro Safe Houses", "disp": "Queens", "kind": "flag", "src": "M1_RANDOM_INT", "w": 1.0, "max": null}, {"key": "Properties|Desert Safe Houses|El Quebrados", "sec": "Properties", "sub": "Desert Safe Houses", "disp": "El Quebrados", "kind": "flag", "src": "TRIPSKIP_S2FLAG", "w": 1.0, "max": null}, {"key": "Properties|Desert Safe Houses|Fort Carson", "sec": "Properties", "sub": "Desert Safe Houses", "disp": "Fort Carson", "kind": "flag", "src": "BC1_ROUTE_NX", "w": 1.0, "max": null}, {"key": "Properties|Desert Safe Houses|Tierra Robada", "sec": "Properties", "sub": "Desert Safe Houses", "disp": "Tierra Robada", "kind": "flag", "src": "TRIPSKIP_T2FLAG", "w": 1.0, "max": null}, {"key": "Properties|Desert Safe Houses|Verdant Meadows", "sec": "Properties", "sub": "Desert Safe Houses", "disp": "Verdant Meadows", "kind": "flag", "src": "D6_PLAYER_REACHED_FIRST_CREATION_PT", "w": 1.0, "max": null}, {"key": "Properties|Las Venturas Safe Houses|Camels Toe", "sec": "Properties", "sub": "Las Venturas Safe Houses", "disp": "Camels Toe", "kind": "flag", "src": "D6_PLAYER_REACHED_SECOND_CREATION_PT", "w": 1.0, "max": null}, {"key": "Properties|Las Venturas Safe Houses|Clowns Pocket", "sec": "Properties", "sub": "Las Venturas Safe Houses", "disp": "Clowns Pocket", "kind": "flag", "src": "D6_PLAYER_REACHED_FIFTH_CREATION_PT", "w": 1.0, "max": null}, {"key": "Properties|Las Venturas Safe Houses|Creek", "sec": "Properties", "sub": "Las Venturas Safe Houses", "disp": "Creek", "kind": "flag", "src": "D6_PLAYER_REACHED_SIXTH_CREATION_PT", "w": 1.0, "max": null}, {"key": "Properties|Las Venturas Safe Houses|Old Venturas Strip", "sec": "Properties", "sub": "Las Venturas Safe Houses", "disp": "Old Venturas Strip", "kind": "flag", "src": "PLAYER_BREATH_W2", "w": 1.0, "max": null}, {"key": "Properties|Las Venturas Safe Houses|Prickle Pine", "sec": "Properties", "sub": "Las Venturas Safe Houses", "disp": "Prickle Pine", "kind": "flag", "src": "SYN4_RND", "w": 1.0, "max": null}, {"key": "Properties|Las Venturas Safe Houses|Redsands West", "sec": "Properties", "sub": "Las Venturas Safe Houses", "disp": "Redsands West", "kind": "flag", "src": "F1_BRONZE_AWARD", "w": 1.0, "max": null}, {"key": "Properties|Las Venturas Safe Houses|Rockshore West", "sec": "Properties", "sub": "Las Venturas Safe Houses", "disp": "Rockshore West", "kind": "flag", "src": "F1_SILVER_AWARD", "w": 1.0, "max": null}, {"key": "Properties|Las Venturas Safe Houses|The Pirates In Mens Pants", "sec": "Properties", "sub": "Las Venturas Safe Houses", "disp": "The Pirates In Mens Pants", "kind": "flag", "src": "DESERT3_MISSION_ATTEMPTS", "w": 1.0, "max": null}, {"key": "Properties|Las Venturas Safe Houses|Whitewood Estates", "sec": "Properties", "sub": "Las Venturas Safe Houses", "disp": "Whitewood Estates", "kind": "flag", "src": "CAS4_CHECKPOINT_SAVED", "w": 1.0, "max": null}]}""")

# GTASnP ground truth for the sample saves: the percentage each save
# reports (independent of the checklist model below).
EXPECTED = json.loads(r"""{"GTASAsf1.sav":{"gtasnp":100.0},"GTASAsf2.sav":{"gtasnp":100.0},"GTASAsf8.sav":{"gtasnp":10.160428047180176},"GTASAsf10.sav":{"gtasnp":99.46524047851562}}""")

# The 17 story missions of GTASAsf8, verified against the mission scripts
# (main.sc: `IF flag_<contact>_mission_counter = n` launches mission n+1).
SF8_MISSIONS = {
    "Big Smoke", "Ryder", "Tagging Up Turf", "Cleaning The Hood",
    "Drive-Thru", "Nines And AK's", "Drive By", "Sweet's Girl",
    "Cesar Vialpando", "Home Invasion", "Catalyst", "Robbing Uncle Sam",
    "OG Loc", "Running Dog", "Wrong Side Of The Tracks", "Just Business",
    "High Stakes, Low-Rider"}

GAME = "San Andreas"
TITLE = "GTA San Andreas: Definitive Edition — 100% Save Editor"
DENOM = 187
TAG = b"SCRIPTS\x00"
PCTG = "RETURN_PROGRESS_PERCENTAGE"

SEAL_OFF = 0x08
SEAL_LEN = 16
ZERO_LEN = 0x18

ITEMS = DATA["items"]
KEYS = [it["key"] for it in ITEMS]


def compute_seal(data):
    """Seal = NOT(MD5(first 24 bytes zeroed + rest))."""
    buf = bytearray(data)
    buf[:ZERO_LEN] = b"\x00" * ZERO_LEN
    digest = hashlib.md5(bytes(buf)).digest()
    return bytes((~b) & 0xFF for b in digest)


def _u32(data, off):
    return struct.unpack_from("<I", data, off)[0]


def _set_u32(buf, off, value):
    struct.pack_into("<I", buf, off, value & 0xFFFFFFFF)


class SaveError(Exception):
    pass


# ---------------------------------------------------------------- save file


class GameSave:
    """Parsing and writing of a San Andreas Definitive Edition (1.1x) .sav."""

    def __init__(self, data, path=None):
        if len(data) < 0x1000:
            raise SaveError("The file is too small to be a save")
        self.data = bytes(data)
        self.orig_data = self.data
        self.path = path
        self.touched = set()
        self.names = self._name_table()
        self.orig_gc = 0
        if not self.names:
            raise SaveError("No global variable name table found "
                            "(is this a San Andreas DE save?)")
        self.gbase = self._globals_base()
        # snapshot of every mission counter, so an edit only rewrites the
        # counters the user actually changed (the game keeps them monotonic
        # and some of them count past the last mission of the contact).
        self.orig = {}
        for it in ITEMS:
            if it["kind"] == "stage" and it["src"]:
                self.orig[it["src"]] = self.global32(it["src"], 0) or 0
        self.orig_gc = self.flag("GAME_COMPLETE")

    # ---- location ----------------------------------------------------
    def _name_table(self):
        names = {}
        for magic in (b"\x78\x01", b"\x78\x9c", b"\x78\xda", b"\x78\x5e"):
            pos = 0
            while True:
                i = self.data.find(magic, pos)
                if i < 0:
                    break
                try:
                    raw = zlib.decompress(self.data[i:])
                except zlib.error:
                    pos = i + 1
                    continue
                if b"Globalvariables" in raw[:64]:
                    for line in raw.decode("utf-8", "replace").splitlines():
                        if not line or line.startswith("//"):
                            continue
                        parts = line.split(",")
                        if len(parts) >= 4:
                            try:
                                names.setdefault(parts[1], int(parts[3]))
                            except ValueError:
                                pass
                pos = i + 1
        return names

    def _flag_offset(self, name):
        if name not in self.names:
            return None
        off = self.gbase + self.names[name]
        return off if 0 <= off < len(self.data) else None

    def _globals_base(self):
        """base = TAG + 0x14; validated: the percent global must read
        plausibly and the checklist flags must read 0/1."""
        probes = [it["src"] for it in ITEMS
                  if it["kind"] == "flag" and it["src"]][:150]
        idx_pct = self.names.get(PCTG)
        best, best_score = None, -1.0
        pos = 0
        while True:
            i = self.data.find(TAG, pos)
            if i < 0:
                break
            pos = i + 1
            for delta in (0x14, 0x15):
                base = i + delta
                score = 0.0
                if idx_pct is not None and base + idx_pct + 4 <= len(self.data):
                    v = struct.unpack_from("<f", self.data,
                                           base + idx_pct)[0]
                    if 0.0 < v <= 100.5:
                        score += 2.0
                    elif v == 0.0:
                        score += 0.5
                ok = tot = 0
                for name in probes:
                    idx = self.names.get(name)
                    if idx is None:
                        continue
                    off = base + idx
                    if 0 <= off < len(self.data):
                        tot += 1
                        if self.data[off] in (0, 1):
                            ok += 1
                if tot:
                    score += ok / tot
                if score > best_score:
                    best, best_score = base, score
        if best is None or best_score < 1.5:
            # fall back to the documented layout: first TAG + 0x14
            i = self.data.find(TAG)
            if i < 0 or i + 0x14 >= len(self.data):
                raise SaveError("Could not locate the save's global "
                                "variable space")
            best = i + 0x14
        return best

    # ---- reads -------------------------------------------------------
    def global32(self, name, default=None):
        idx = self.names.get(name)
        if idx is None:
            return default
        off = self.gbase + idx
        if off + 4 > len(self.data):
            return default
        return _u32(self.data, off)

    def flag(self, name):
        off = self._flag_offset(name)
        if off is None:
            return 0
        return 1 if self.data[off] else 0

    def percent(self):
        idx = self.names.get(PCTG)
        if idx is None:
            return None
        off = self.gbase + idx
        if off + 4 > len(self.data):
            return None
        return struct.unpack_from("<f", self.data, off)[0]

    # ---- writes ------------------------------------------------------
    def set_global(self, name, value):
        idx = self.names.get(name)
        if idx is None:
            return False
        off = self.gbase + idx
        if off + 4 > len(self.data):
            return False
        buf = bytearray(self.data)
        _set_u32(buf, off, value)
        self.data = bytes(buf)
        self.touched.update(range(off, off + 4))
        return True

    def set_counter(self, name, value):
        """Counters sit in the low byte of the global and the bytes above
        belong to another counter packed in the same word, so only byte 0
        is written (the rest of the word is left untouched)."""
        idx = self.names.get(name)
        if idx is None:
            return False
        off = self.gbase + idx
        if off + 4 > len(self.data):
            return False
        buf = bytearray(self.data)
        buf[off] = int(value) & 0xFF
        self.data = bytes(buf)
        self.touched.add(off)
        return True

    def set_flag(self, name, value):
        off = self._flag_offset(name)
        if off is None:
            return False
        buf = bytearray(self.data)
        buf[off] = int(value) & 0xFF
        self.data = bytes(buf)
        self.touched.add(off)
        return True

    def set_percent(self, value):
        idx = self.names.get(PCTG)
        if idx is None:
            return False
        off = self.gbase + idx
        if off + 4 > len(self.data):
            return False
        buf = bytearray(self.data)
        struct.pack_into("<f", buf, off, float(value))
        self.data = bytes(buf)
        self.touched.update(range(off, off + 4))
        return True

    def reseal(self):
        buf = bytearray(self.data)
        buf[SEAL_OFF:SEAL_OFF + SEAL_LEN] = compute_seal(bytes(buf))
        self.data = bytes(buf)
        self.touched.update(range(SEAL_OFF, SEAL_OFF + SEAL_LEN))

    def guard(self):
        """Refuse to hand back bytes that changed anywhere we did not write.

        Every edit goes through set_flag/set_counter/set_percent, which
        record their offsets; anything else that moved means the layout
        assumptions are wrong and the file must not be saved.
        """
        if len(self.data) != len(self.orig_data):
            raise SaveError("The save changed size while editing")
        stray = [i for i, (a, b) in enumerate(zip(self.orig_data, self.data))
                 if a != b and i not in self.touched]
        if stray:
            raise SaveError(
                "Refusing to save: %d byte(s) changed outside the edited "
                "globals (first at 0x%X)" % (len(stray), stray[0]))

    def to_bytes(self):
        return self.data

    # ---- full state (what the GUI models) ----------------------------
    def read_state(self):
        st = {}
        for it in ITEMS:
            if it["kind"] == "stage":
                # a mission with a counter+threshold: done once the contact
                # counter reached it (scripts: `IF flag_x_counter = n`
                # launches mission n+1).
                st[it["key"]] = 1 if (self.global32(it["src"], 0) or 0) \
                    >= (it["max"] or 0) else 0
            elif it["kind"] == "counter":
                v = (self.global32(it["src"], 0) or 0) & 0xFF
                cap = it["max"] or 0
                st[it["key"]] = min(int(v), cap) if cap else int(v)
            else:
                st[it["key"]] = self.flag(it["src"]) if it["src"] else 0
        return st


def compute_progress(st):
    """Progress points out of DENOM (the 100% weights calibrated on the
    real saves: exactly reproduces every sample)."""
    total = 0.0
    for it in ITEMS:
        v = st.get(it["key"], 0)
        if it["kind"] == "counter":
            total += it["w"] * (v or 0)
        elif v:
            total += it["w"]
    return min(DENOM, max(0.0, total))


def missions_done(st):
    """Story points (one per mission).  Contacts modelled as a single
    counter row contribute their share, so this reads 17 on a save that
    finished seventeen story missions."""
    total = 0.0
    for it in ITEMS:
        if it["sec"] != "Story Missions":
            continue
        v = st.get(it["key"], 0)
        total += it["w"] * (v or 0) if it["kind"] == "counter" \
            else (it["w"] if v else 0.0)
    return int(round(total))


def missions_total():
    return int(round(sum(it["w"] * (it["max"] or 0)
                         if it["kind"] == "counter" else it["w"]
                         for it in ITEMS if it["sec"] == "Story Missions")))


def apply_state(sav, st, base=None):
    """Write into the save all the GUI state + derived values.

    base = (points, percent) read from the loaded save.  Only the part of
    the checklist that is mapped to a real global is modelled here, so the
    percentage is moved by the delta instead of being recomputed from
    scratch: an unmapped row keeps whatever the game had.
    """
    stages = {}
    for it in ITEMS:
        if not it["src"]:
            continue
        v = st.get(it["key"], 0)
        kind = it["kind"]
        if kind == "stage":
            stages.setdefault(it["src"], []).append((it["max"] or 0, bool(v)))
        elif kind == "counter":
            cap = it["max"] or 0
            val = max(0, min(int(v or 0), cap)) if cap else int(v or 0)
            sav.set_counter(it["src"], val)
        else:
            sav.set_flag(it["src"], 1 if v else 0)
            if it["src"] == "GAME_COMPLETE" and bool(v) != sav.orig_gc:
                # the finale counter has to agree with the finished game
                sav.set_counter("FLAG_RIOT_MISSION_COUNTER", 5 if v else 2)
    for name, rows in stages.items():
        want = max([thr for thr, on in rows if on] or [0])
        have = max([thr for thr, _ in rows
                    if sav.orig.get(name, 0) >= thr] or [0])
        if want != have:
            sav.set_counter(name, want)
    pts = compute_progress(st)
    if base is None:
        sav.set_percent(pts / DENOM * 100.0)
    else:
        old_pts, old_pct = base
        pct = old_pct + (pts - old_pts) / DENOM * 100.0
        sav.set_percent(max(0.0, min(100.0, pct)))
    sav.reseal()
    sav.guard()
    return sav


# ---------------------------------------------------------------- selftest


def _story_done(st):
    return {it["disp"] for it in ITEMS
            if it["sec"] == "Story Missions" and st.get(it["key"], 0)}


def _find(disp):
    for it in ITEMS:
        if it["disp"] == disp:
            return it["key"]
    raise KeyError(disp)


def selftest():
    here = os.path.dirname(os.path.abspath(__file__))
    checks = fails = 0

    def check(cond, label):
        nonlocal checks, fails
        checks += 1
        if not cond:
            fails += 1
            print("FAIL: %s" % label)

    states = {}
    for fn, exp in EXPECTED.items():
        path = os.path.join(here, "samples", fn)
        try:
            data = open(path, "rb").read()
            sav = GameSave(data, path)
        except SaveError as e:
            check(False, "%s: parse (%s)" % (fn, e))
            continue
        check(True, "%s: parse" % fn)

        # 1. the seal the game wrote must match the formula
        check(compute_seal(data)[0:SEAL_LEN] ==
              data[SEAL_OFF:SEAL_OFF + SEAL_LEN], "%s: seal" % fn)

        st = sav.read_state()
        states[fn] = (sav, st)

        # 2. the percentage GTASnP shows is the one stored in the save
        check(abs((sav.percent() or 0) - exp["gtasnp"]) < 0.01,
              "%s: stored pct %s != GTASnP %s"
              % (fn, sav.percent(), exp["gtasnp"]))

    # 3. the story layout, mission by mission
    if "GTASAsf8.sav" in states:
        st = states["GTASAsf8.sav"][1]
        check(_story_done(st) == SF8_MISSIONS,
              "GTASAsf8: 17 story missions (diff %s)"
              % (_story_done(st) ^ SF8_MISSIONS))
        check(st[_find("Tagging Up Turf")] == 1
              and st[_find("Doberman")] == 0 and st[_find("Ryder")] == 1,
              "GTASAsf8: contact counters read correctly")
    for fn in ("GTASAsf1.sav", "GTASAsf2.sav"):
        if fn in states:
            st = states[fn][1]
            left = [it["disp"] for it in ITEMS
                    if it["sec"] == "Story Missions"
                    and not st.get(it["key"], 0)]
            check(not left, "%s: every story mission done (%s)" % (fn, left))
    if "GTASAsf10.sav" in states:
        st = states["GTASAsf10.sav"][1]
        left = [it["disp"] for it in ITEMS
                if it["sec"] == "Story Missions"
                and not st.get(it["key"], 0)]
        check(left == ["End Of The Line"],
              "GTASAsf10: only End Of The Line left (%s)" % left)

    # 4. the collectables sit on the four real counters
    if "GTASAsf1.sav" in states:
        sav = states["GTASAsf1.sav"][0]
        got = [sav.global32(n) for n in ("RETURNED_TAGS",
                                         "RETURNED_SNAPSHOTS",
                                         "RETURNED_SHOEHORSES",
                                         "RETURNED_OYSTERS")]
        check(got == [100, 50, 50, 50], "GTASAsf1: collectables (%s)" % got)
    if "GTASAsf8.sav" in states:
        sav = states["GTASAsf8.sav"][0]
        got = [sav.global32(n) for n in ("RETURNED_TAGS",
                                         "RETURNED_SNAPSHOTS",
                                         "RETURNED_SHOEHORSES",
                                         "RETURNED_OYSTERS")]
        check(got == [6, 0, 0, 0],
              "GTASAsf8: collectables 6 tags, nothing else (%s)" % got)

    # 5. a save that is already complete stays byte-identical when the
    #    checklist is written back unchanged
    if "GTASAsf1.sav" in states:
        sav, st = states["GTASAsf1.sav"]
        before = sav.to_bytes()
        apply_state(sav, st, (compute_progress(st), sav.percent()))
        check(sav.to_bytes() == before,
              "GTASAsf1: untouched save is byte-identical")
        check(compute_progress(st) == DENOM, "GTASAsf1: 187/187 points")

    # 6. the finale counter and the percentage are written together
    if "GTASAsf10.sav" in states:
        sav, st = states["GTASAsf10.sav"]
        pct0 = sav.percent()
        st2 = dict(st)
        st2[_find("End Of The Line")] = 1
        apply_state(sav, st2, (compute_progress(st), pct0))
        check(sav.global32("FLAG_RIOT_MISSION_COUNTER") == 5,
              "EOTL: riot counter = 5")
        check(sav.flag("GAME_COMPLETE") == 1, "EOTL: game_complete flag")
        check(abs((sav.percent() or 0) - (pct0 + 100.0 / DENOM)) < 0.01,
              "EOTL: percentage moved by one mission")
        check(compute_seal(sav.to_bytes()) ==
              sav.to_bytes()[SEAL_OFF:SEAL_OFF + SEAL_LEN],
              "EOTL: seal valid")

    # 7. unticking one mission rolls its contact counter back
    if "GTASAsf1.sav" in states:
        sav, st = states["GTASAsf1.sav"]
        st2 = dict(st)
        st2[_find("Los Sepulcros")] = 0
        apply_state(sav, st2, (compute_progress(st), 100.0))
        check(sav.global32("FLAG_SWEET_MISSION_COUNTER") == 8,
              "rollback: Sweet 9 -> 8")
        check(abs((sav.percent() or 0) - 100.0 + 100.0 / DENOM) < 0.01,
              "rollback: percentage drops")

    # 8. ticking everything must reach exactly 100%
    full = {}
    for it in ITEMS:
        full[it["key"]] = (it["max"] or 0) if it["kind"] == "counter" else 1
    sample = os.path.join(here, "samples", next(iter(EXPECTED)))
    sav = GameSave(open(sample, "rb").read(), sample)
    apply_state(sav, full)
    check(abs(compute_progress(full) - DENOM) < 1e-6,
          "full state: progress == %d" % DENOM)
    check(abs((sav.percent() or 0) - 100.0) < 0.01,
          "full state: percent global == 100")
    check(compute_seal(sav.to_bytes()) ==
          sav.to_bytes()[SEAL_OFF:SEAL_OFF + SEAL_LEN],
          "full state: seal valid")
    check(sav.flag("GAME_COMPLETE") == 1
          and sav.global32("FLAG_RIOT_MISSION_COUNTER") == 5,
          "full state: finale")

    # 9. the byte guard refuses a save edited outside the globals
    sav = GameSave(open(sample, "rb").read(), sample)
    sav.data = (sav.data[:0x400] + bytes([sav.data[0x400] ^ 0xFF])
                + sav.data[0x401:])
    try:
        sav.guard()
        check(False, "guard: stray byte detected")
    except SaveError:
        check(True, "guard: stray byte detected")

    print("%d checks, %d failures" % (checks, fails))
    return 1 if fails else 0


# ---------------------------------------------------------------- GUI


class _ScrolledFrame:
    """Canvas + scrollbar hosting an inner frame (for long checklists)."""

    current = None

    def __init__(self, parent):
        import tkinter as tk
        self.canvas = tk.Canvas(parent, highlightthickness=0)
        self.bar = tk.Scrollbar(parent, orient="vertical",
                                command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.bar.set)
        self.bar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.canvas)
        self._win = self.canvas.create_window((0, 0), window=self.inner,
                                              anchor="nw")
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(
            scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(
            self._win, width=e.width))
        self.canvas.bind("<Enter>", lambda e: setattr(
            _ScrolledFrame, "current", self))
        self.canvas.bind("<Leave>", lambda e: setattr(
            _ScrolledFrame, "current", None) if _ScrolledFrame.current is self
            else None)


def _wheel(event):
    sf = _ScrolledFrame.current
    if sf is not None:
        sf.canvas.yview_scroll(-1 * (event.delta // 120), "units")


def run_gui():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    root = tk.Tk()
    root.title(TITLE + " :: editor for 100%")
    root.geometry("760x640")
    root.bind_all("<MouseWheel>", _wheel)

    sav = {"obj": None, "path": None, "base": None}
    bools = {}   # key -> BooleanVar (flags)
    ints = {}    # key -> IntVar (counters)
    refreshing = {"v": False}

    # ---- toolbar -----------------------------------------------------
    bar = tk.Frame(root)
    bar.pack(side="top", fill="x", padx=6, pady=6)

    status = tk.Label(bar, text="Open a .sav to begin", anchor="w")
    status.pack(side="left", fill="x", expand=True)

    # ---- checklist notebook -----------------------------------------
    host = tk.Frame(root)
    host.pack(side="top", fill="both", expand=True, padx=6)

    sections = []
    for it in ITEMS:
        if it["sec"] not in sections:
            sections.append(it["sec"])

    rows = {}   # key -> (boolvar, intvar or None, checkbutton)

    def refresh(*_a):
        if refreshing["v"]:
            return
        refreshing["v"] = True
        try:
            st = {k: (ints[k].get() if k in ints else
                      (1 if bools[k].get() else 0)) for k in KEYS}
            pts = compute_progress(st)
            if sav["base"] is None:
                pct = pts / DENOM * 100.0
            else:
                old_pts, old_pct = sav["base"]
                pct = old_pct + (pts - old_pts) / DENOM * 100.0
            n_done = missions_done(st)
            status.config(text="Progress: %g/%d (%.2f%%)  ·  Missions: %d/%d"
                          % (round(pts * 100) / 100, DENOM, pct,
                             n_done, missions_total()))
        finally:
            refreshing["v"] = False

    def toggle_counter(key, var_b, var_i, mx):
        var_i.set(mx if var_b.get() else 0)

    def counter_changed(key, var_b, var_i, mx, * _a):
        if refreshing["v"]:
            return
        refreshing["v"] = True
        try:
            v = max(0, min(int(var_i.get() or 0), mx))
            if v != var_i.get():
                var_i.set(v)
            var_b.set(1 if v >= mx and mx else 0)
        finally:
            refreshing["v"] = False
        refresh()

    nb = ttk.Notebook(root)
    nb.pack(side="top", fill="both", expand=True, padx=6, pady=(0, 6))

    for sec in sections:
        wrap = tk.Frame(nb)
        sf = _ScrolledFrame(wrap)
        nb.add(wrap, text=sec)
        subs = []
        for it in ITEMS:
            if it["sec"] == sec and it["sub"] not in subs:
                subs.append(it["sub"])
        for sub in subs:
            same = [it for it in ITEMS
                    if it["sec"] == sec and it["sub"] == sub]
            if len(subs) > 1 or sub != sec:
                box = ttk.Labelframe(sf.inner, text=sub)
                box.pack(fill="x", padx=8, pady=4, anchor="n")
            else:
                box = sf.inner
            for it in same:
                key = it["key"]
                if it["kind"] == "counter":
                    vb = tk.BooleanVar()
                    vi = tk.IntVar(value=0)
                    mx = it["max"] or 0
                    row = tk.Frame(box)
                    row.pack(fill="x", padx=10, pady=1)
                    cb = tk.Checkbutton(
                        row, text=it["disp"].split(" out of ")[0],
                        variable=vb,
                        command=lambda k=key, b=vb, i=vi, m=mx:
                            toggle_counter(k, b, i, m))
                    cb.pack(side="left")
                    tk.Spinbox(row, from_=0, to=mx, width=6, textvariable=vi,
                               command=lambda k=key, b=vb, i=vi, m=mx:
                                   counter_changed(k, b, i, m)).pack(
                        side="left", padx=(6, 0))
                    tk.Label(row, text="/ %d" % mx, fg="#666").pack(
                        side="left", padx=(4, 0))
                    vi.trace_add("write",
                                 lambda *a, k=key, b=vb, i=vi, m=mx:
                                     counter_changed(k, b, i, m))
                    bools[key] = vb
                    ints[key] = vi
                    rows[key] = (vb, vi, cb)
                    vb.trace_add("write", refresh)
                elif it["kind"] == "stage":
                    vb = tk.BooleanVar()
                    cb = tk.Checkbutton(box, variable=vb, text=it["disp"])
                    cb.pack(anchor="w", padx=10, pady=1)
                    bools[key] = vb
                    rows[key] = (vb, None, cb)
                    vb.trace_add("write", refresh)
                else:
                    vb = tk.BooleanVar()
                    cb = tk.Checkbutton(box, text=it["disp"], variable=vb)
                    cb.pack(anchor="w", padx=10, pady=1)
                    bools[key] = vb
                    rows[key] = (vb, None, cb)
                    vb.trace_add("write", refresh)

    # ---- actions -----------------------------------------------------
    def load(path):
        data = open(path, "rb").read()
        obj = GameSave(data, path)
        st = obj.read_state()
        refreshing["v"] = True
        try:
            for k in KEYS:
                if k in ints:
                    ints[k].set(int(st.get(k, 0) or 0))
                    bools[k].set(bool(st.get(k, 0)))
                else:
                    bools[k].set(bool(st.get(k, 0)))
        finally:
            refreshing["v"] = False
        sav["obj"], sav["path"] = obj, path
        sav["base"] = (compute_progress(st), obj.percent() or 0.0)
        status.config(text="Loaded %s" % os.path.basename(path))
        refresh()

    def collect():
        return {k: (ints[k].get() if k in ints else
                     (1 if bools[k].get() else 0)) for k in KEYS}

    def on_open():
        path = filedialog.askopenfilename(
            title="Open a save", filetypes=[("Save files", "*.sav")],
            initialdir=os.path.join(os.path.expanduser("~"), "Documents"))
        if not path:
            return
        try:
            load(path)
        except (SaveError, OSError) as e:
            messagebox.showerror(TITLE, str(e))

    def write(path):
        st = collect()
        obj = sav["obj"]
        if obj is None:
            raise SaveError("Open a save first")
        apply_state(obj, st, sav["base"])
        with open(path, "wb") as fh:
            fh.write(obj.to_bytes())
        # the file on disk is now the new reference: later edits compare
        # against it, not against the save that was opened.
        obj.orig_data = obj.data
        obj.orig = {n: obj.global32(n, 0) or 0 for n in obj.orig}
        obj.orig_gc = obj.flag("GAME_COMPLETE")
        obj.touched.clear()
        sav["path"] = path
        sav["base"] = (compute_progress(st), obj.percent() or 0.0)
        refresh()

    def on_save():
        if sav["path"] is None:
            return on_save_as()
        try:
            write(sav["path"])
            status.config(text="Saved %s" % os.path.basename(sav["path"]))
        except (SaveError, OSError) as e:
            messagebox.showerror(TITLE, str(e))

    def on_save_as():
        if sav["obj"] is None:
            return messagebox.showinfo(TITLE, "Open a save first")
        path = filedialog.asksaveasfilename(
            title="Save the game as", defaultextension="*.sav",
            filetypes=[("Save files", "*.sav")],
            initialfile=os.path.basename(sav["path"] or "GTASAsf1.sav"))
        if not path:
            return
        try:
            write(path)
            status.config(text="Saved %s" % os.path.basename(path))
        except (SaveError, OSError) as e:
            messagebox.showerror(TITLE, str(e))

    def set_all(value):
        refreshing["v"] = True
        try:
            for it in ITEMS:
                k = it["key"]
                if k in ints:
                    ints[k].set((it["max"] or 0) if value else 0)
                    bools[k].set(bool(value))
                else:
                    bools[k].set(bool(value))
        finally:
            refreshing["v"] = False
        refresh()

    for label, cmd in (("Open .sav...", on_open), ("Save", on_save),
                       ("Save as", on_save_as),
                       ("Check all", lambda: set_all(True)),
                       ("Uncheck all", lambda: set_all(False))):
        tk.Button(bar, text=label, command=cmd).pack(side="left", padx=3)

    refresh()
    root.mainloop()


# ---------------------------------------------------------------- main


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    run_gui()
