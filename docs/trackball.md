# The trackball

How a Keychron Nape Pro behaves, and how a program talks to it. This page is for people who wonder why something here is the way it is, or who want to write a tool of their own. To change your buttons you need none of it: that is what the [recipes](recipes.md) are for.

We found no description by Keychron of how programs talk to it. What is here comes from several places, and a word in brackets says which:

| Word | Where it comes from |
|---|---|
| manual | Keychron's [manual](https://www.keychron.com/pages/keychron-nape-pro-user-manual) |
| launcher | what [Keychron's launcher](https://launcher.keychron.com) says, does, or loads about the trackball |
| source | the [firmware source that Keychron has published](https://github.com/Keychron/zmk/tree/rtl8762g). It is for some of its keyboards. We found none for the trackball, but it answers the same basic messages |
| update file | read out of Keychron's update to firmware 1.3.3. Good evidence, but nothing that Keychron has said |
| measured | seen by us on a real trackball: [which one, and what we didn't try](#what-has-been-tried-and-on-what) |
| others | reported by other owners, not checked by us |

All of it is about firmware 1.3.3, from November 2026. Older ones have no exact angle and no speed for each layer, so `nape` asks you to update them first. Newer ones may be different again.

## The buttons

From above, with M1 and M2 towards you (manual):

```
 03      04
   (ball)       the wheel goes round the ball
 01      02
 M1      M2
```

The trackball counts them in an order of its own. The number is a button's place in every list. The bit stands for it where several can be meant at once: M1 and M2 together are 16 + 32 = 48.

| Button | Number | Bit | What it does when it is new (manual) | Its code then (measured, others) |
|---|---|---|---|---|
| 03 | 0 | 1 | the ball scrolls | `522A` |
| 04 | 1 | 2 | next angle | `7E2B` |
| 01 | 2 | 4 | back | `00D4` |
| 02 | 3 | 8 | next speed | `7E2C` |
| M1 | 4 | 16 | click | `00D1` |
| M2 | 5 | 32 | right click | `00D2` |
| the wheel | | | volume | `00A9` clockwise, `00AA` anticlockwise |

- The manual calls 03 a lock. With this code the ball scrolls only while 03 is down (launcher, others).
- There is a seventh place, number 6, that the launcher doesn't show. This project leaves Keychron's code in it, `522B`. The round button is for connections only (manual).
- One owner's trackball came with other buttons (others). So `nape setup` saves what is on yours before it writes anything.

## How it lies

The trackball can't feel which way it lies, so it has to be told. The angle is how far it is turned clockwise, seen from above (manual, launcher):

| M1 and M2 are | towards you | on the left | away from you | on the right |
|---|---|---|---|---|
| Angle | 0 | 90 | 180 | 270 |

- Each layer has an angle of its own. The button for the next angle changes only the layer that is on (launcher).
- A layer without a saved angle takes its number in the launcher times 45 degrees: Layer 0 points at 0, Layer 1 at 45, and so on up to 315 (update file, measured). Up to firmware 1.3.0 it was 0 everywhere. Resetting the angles in the launcher brings these steps back (update file).
- So a change of layer can send the pointer off at a slant. That is why `nape` writes your angle on all eight.
- `side` in `settings.toml` is one of these four. `angle` is any whole number from 0 to 359, for a trackball that lies a little crooked.

## Layers, and their two numberings

A layer is a full set: six buttons and the wheel. The launcher counts them from 0. The trackball counts them from 1, because under them is one more that the launcher hides (launcher). In the code here, a layer's number is always the trackball's.

| Trackball | Launcher | What it is here |
|---|---|---|
| 0 | hidden | never written |
| 1 | Layer 0 | `[everyday]` |
| 2, 3, 4 | Layer 1, 2, 3 | your modes |
| 5 | Layer 4 | the wheel for "switch tabs" |
| 6 | Layer 5 | spare |
| 7 | Layer 6 | the second set, while its button is down |
| 8 | Layer 7 | quiet, for practice: of the single buttons only the click does something |
| 9 | none | the trackball's own: rolling the ball presses one of four shortcuts |
| 10 | none | the trackball's own: rolling the ball scrolls |

If several are on, the highest one counts (source, others). Pairs of buttons and the ball's four shortcuts don't belong to a layer. They are there once, for all of them (measured).

## Key codes

A key is a number of two bytes, written here in hexadecimal. The numbers are those of QMK, which many keyboards use (source). The ones from `7E00` on are Keychron's own (launcher).

| Code | What it is |
|---|---|
| `0000`, `0001` | nothing; whatever the layer below has there |
| `0004` to `00A4` | a key of the keyboard: `0004` is A, `0028` is Return |
| `00A8` to `00AE` | sound keys: `00A9` is louder, `00AE` is play |
| `00D1` to `00D5` | click, right click, middle click, back, forward |
| `00D9` to `00DC` | scroll up, down, left, right |
| `00E0` to `00E3` | Control, Shift, Option and Command on their own |
| `0100`, `0200`, `0400`, `0800` on top | with Control, Shift, Option, Command: `0806` is Command-C |
| `5220` + layer | that layer, for as long as the button is down: `5227` is the second set, `522A` lets the ball scroll |
| `5260` + layer | that layer on, and off again with the next press: `526A` is the launcher's scroll lock |
| `7E29` | this button has a press and a hold |
| `7E2B`, `7E2C`, `7E2E`, `7E30` | next angle, next speed, double click, click lock |

A key is a place on the keyboard, not a letter. `0004` is A on an American keyboard and Q on a French one, and then "select all" would quit the app. That is what `keyboard` in `settings.toml` is for. Not every key is of use on a Mac. F14 and F15 change the brightness, F21 to F24 don't exist, and the Globe key (fn) has no code. Nape.app listens to F13 and F16 to F20.

## Press and hold

A button that has both carries the code `7E29`. What it does is in a second list: the press, the hold and a time.

- The press counts when the button comes up. After about 0.4 s it is a hold instead (measured: 0.39 s). The launcher shows a time from 200 to 500 ms, but it changes nothing (measured, update file).
- The trackball keeps 25 of these. The next one was lost without a word (measured). The update file has room for 30, so yours may keep more. This project needs 25 at most: five in each of four modes and five in the second set.
- Press and hold can't both be a mouse button. A layer can only be on the hold. The wheel has no hold (launcher).
- The click has none here. It would have to wait to see whether it becomes a hold, and dragging would stop working (others).
- The key on a hold stays down until you let go, so the Mac repeats it. Nape.app asks macOS for slower repeats, for the trackball only.
- A button that was made plain again still takes up one of the 25, although it reads back empty (measured). It has to be deleted, and that works only while the button is plain.

## Pairs

Two buttons at once have a list of their own, with 30 places (update file, measured). Each pair has a press, a hold, and a time that the first button waits for the second. The launcher allows up to four buttons in one. This project uses two.

- That wait also delays the first button when no second one comes. With 200 ms on the click button, dragging was broken (measured). Here it is 45 ms for a pair with the click button, 150 ms for one with the button of the second set, and 380 ms for the rest.
- The hold of a pair also starts 0.39 s after the first button went down (measured).
- If the second button comes too late, the first one's hold starts at once. The button of the second set is the exception: there the second button waits until the first has become a hold (measured).
- The second set needs 0.4 s to come on. Two buttons that go down at the same moment are a pair before that. So here those pairs do the same as the second set. Only the one with the click button can have a job of its own, such as the ring.
- Once there are any pairs, a button with a plain code sends nothing. Only the click still works (measured). So every other button here has a press and a hold, even if one of them is empty.
- A stored macro does nothing on a pair or on a hold (measured).

The trackball says which buttons are down, never what they did. The live view and practice work that out from these rules. They were right for 267 of 273 presses that we logged. `nape test` shows what the Mac really gets.

## Speed

There are five steps: 400, 800, 1600, 3200 and 4000. A new trackball starts at 1600 (manual). A layer follows the trackball's step, or it has five of its own. When it gets its first own step, all five go back to those numbers (measured). So choose the step first, and write its speed after that.

## Why "switch tabs" takes two

Some browsers show a list of your tabs at Control-Tab, and it stays for as long as Control is down. So Control has to stay down while the wheel presses Tab again and again.

- A shortcut brings its own Control and lets go of it at the next key (source).
- The Control key on its own, `00E0`, stays down until you let go, whatever else is pressed (source).
- A hold can do one thing only. It can keep Control down or change what the wheel does. QMK has a code for both, and here it typed a letter (measured).

So the trackball does one half and the Mac does the other:

1. You hold the two buttons. The trackball presses Control and keeps it down.
2. macOS tells every app when Control goes down. That takes no permission (measured).
3. Nape.app asks the trackball which buttons are down. If it is those two, it turns on layer 5. So the Control key on your keyboard changes nothing.
4. The wheel of layer 5 sends Control-Tab, or Control-Shift-Tab the other way.
5. You let go and Control comes up. Nape.app goes back to your mode.

## Talking to it over USB

By cable it is `3434:0440`. The part to open has usage page `FF60` and usage `61`. macOS asked for no permission for that (measured, on macOS 27). Reading the keys that it presses does need Input Monitoring. The receiver passes the same messages on (others), and Bluetooth has no such channel (update file). This project uses only the cable.

A message is always 32 bytes, and so is the answer. The first byte says what it is about. If that is `A7`, the second one does. Then come the values, in the order of the tables, and zeros to the end. The messages without `A7` are in Keychron's source. The ones with it are what the launcher sends.

- Values `in this type` are hexadecimal. The code here has them as ordinary numbers: there, `A7 2D` is 167, 45.
- The places of bytes are ordinary numbers, counted from 0. Times are in milliseconds.
- After `A7`, the low byte of a number comes first: Command-C, `0806`, is sent as `06 08`. In all other messages the high byte comes first.
- Steps go from `00` to `04`, the places of pairs from `00` to `1D`.
- An answer begins like its question. `FF` in front means that the trackball doesn't know the question (source).
- When the layer, the angle or the speed changes, it sends a message with `A3` in front by itself (measured for the layer, others). So look at how an answer begins before you take it for yours.
- While a program asks all the time, the launcher can't connect (measured). So close the live view, practice and `nape test` first.

| | To read it | In the answer | To write it |
|---|---|---|---|
| buttons | `12`, offset (2 bytes), how many bytes, 28 at most | codes from byte 4. A layer is 14 bytes | `05`, layer, `00`, button, code |
| the wheel. Way `01` is clockwise, `00` anticlockwise | `14`, layer, `00`, way | 4-5 code | `15`, layer, `00`, way, code |
| a press and a hold | `A7 26`, layer, `00`, button | 5-6 press, 7-8 hold, 9-10 time | `A7 25`, layer, `00`, button, press, hold, time |
| a pair. Layer `00` is all of them | `A7 28`, place | 3-4 wait, 5 layer, 6 buttons, 7-8 press, 9-10 hold. An empty place may not answer | `A7 27`, place, wait, layer, buttons, press, hold |
| the ball's four shortcuts | `A7 2A` | from 2: up, down, left, right | `A7 29`, up, down, left, right |
| a layer's angle | `A7 44`, layer | 2 is `00` if it worked, 3-4 degrees | `A7 45`, layer, degrees |
| the trackball's step | `A7 21` | 2 step | not used here |
| the speed of that step | `A7 24`, step | 2-3 speed | `A7 23`, step, speed |
| a layer's own step. `FF`: it follows the trackball | `A7 40`, layer | 2 step | `A7 41`, layer, step |
| the speed of a layer's step | `A7 3E`, layer, step | 2 is `00` if it worked, 5-6 speed | `A7 3F`, layer, step, speed |

The rest that is used here:

| Message | What it does |
|---|---|
| `A1` | the firmware, as text from byte 1: `v1.3.3-ZK` and a date |
| `A3` | byte 1 is the highest layer that is on. On the way to another one it can say `01` for a moment (measured) |
| `02 03` | byte 3 has the buttons that are down, as bits |
| `11` | byte 1 is how many layers there are: `09` |
| `A7 31` | byte 2 is the battery, in percent |
| `A7 2D`, layer | changes the layer. Only `01` to `08` |
| `A7 2F`, layer, `00`, button | deletes a press and a hold. The launcher expects `A7 25` in front of the answer |
| `A7 2E FF` | deletes all pairs |

### Writing safely

1. Ask which buttons are down, and wait until none is. A button that was rewritten while it was held left the click down for every mouse, until the cable had been out for ten seconds (measured).
2. Write a button's code before its press and hold, because a new code empties them (measured). Pairs come after that. They are a list: delete all of them, then write all of them.
3. The angle comes last, because it turns the pointer.
4. Read everything back. The trackball also says yes to what it doesn't keep (measured, update file).

This puts "copy" and "paste" on 04 in layer 1:

```
05 01 00 01 08 06                    04 is a plain Command-C for a moment
A7 2F 01 00 01                       so that an old press and hold can be deleted
05 01 00 01 7E 29                    04 has a press and a hold
A7 25 01 00 01 06 08 19 08 C8 00     Command-C, Command-V, 200 ms
```

### Never send

| | Why not |
|---|---|
| anything on usage page `8C` | that is the way in for new firmware (launcher) |
| `0B`, `A7 15`, and `7E03` as the code of a button | they make a device wait for new firmware (launcher) |
| `06`, `0A`, `0F`, `10`, `AB` | they reset the buttons, wipe the memory, write over the stored macros, wipe them, and start the factory's own tests (source) |
| `A7 2D` with `00` or more than `08` | the number isn't checked (update file) |
| `A7 39`, and any `A7` that isn't in the tables above | `A7 39` is an older way to set an angle, and doesn't check the layer either (others). The rest we don't know |

We didn't try whether the trackball obeys all of them. `13` writes many buttons at once and is of no use: they read back right, and the buttons went on as before (others).

## The launcher's file

Export in the launcher and `nape backup` write the same kind of file. Numbers in it are decimal:

```
{"id": 875824192, "version": 2,
 "keymap":  [nine layers of {"col": 1, "val": 32297}],       seven places each
 "knob":    [nine of {"cw": 169, "ccw": 170}],
 "tapHold": [nine layers of {"col": 1, "tap": 2054, "held": 2073, "tappingTerm": 200}],
 "simult":  [{"cols": 48, "layer": 0, "timeout": 45, "tap": 40, "held": 2052}],
 "MD5": "..."}
```

- The first of the nine layers is the hidden one. `cols` is the two buttons as bits. `id` is `3434` and `0440` as one number.
- `MD5` is the checksum of `{"keymap":...,"knob":...,"tapHold":...,"simult":...}`: these four in this order, without spaces, and what is inside them as it stands in the file. The launcher refuses a file where it is wrong. `made/nape-layers.json` has none, because only `napectl` reads it.
- The angles, the speeds, the ball's shortcuts and the macros aren't in it. `nape backup` adds the first three as `angles`, `speeds` and `gestures`, and the launcher ignores them.
- An import deletes all pairs first, and it can clear the ball's shortcuts (launcher). Run `nape apply` after one.

## What it remembers

- Whatever you write is saved at once. There is no message for saving (others).
- **That includes the mode.** `A7 2D` also sets the layer that the trackball starts with, and it is written to its memory every time (update file). Keychron states no limit for that. So Nape.app sends it only when the layer has to change: when you go to an app with other buttons, and there and back for practice and for each "switch tabs". `on = false` under `[follow]` in `settings.toml` stops the first of these. The second set isn't one of them, because the trackball turns it on by itself.
- **A factory reset**: hold 01, 02, 03 and 04 for three seconds. The light blinks three times (manual). The layers are then 45 degrees apart again (update file). `nape apply` puts your buttons back.
- **New firmware** can lose what is on the trackball (others). Most of what an older one saved doesn't fit the new one (update file). Run `nape backup` before and `nape apply` after. If yours is too old for `nape`, use Export in the launcher before the update.

## What has been tried, and on what

One trackball with firmware 1.3.3, on its cable, on a Mac with macOS 27. Everything marked as measured was seen there, and yours may differ. That one runs the private setup that this one was made from, with the click on 04 and the right click on 02. The part that reads and writes the trackball comes from there too, with some changes.

This version itself has only run with the pretend trackball of the tests. So we haven't tried these on a real one:

- this version as a whole: `install.sh`, `nape apply`, `nape restore` and the app
- the default settings as they come, with the clicks on M1 and M2
- "ball scrolls" on a hold. The launcher offers it, and 03 comes with it as a plain key
- "switch tabs" from beginning to end, and the slower repeats of a held key. Both should work, but nobody has confirmed it by hand yet
- M1 and M2 towards you or away from you, and a `pointer` speed other than 1600
- the receiver, Bluetooth, a factory reset and any other firmware
- another macOS. On 15 and 26 the app installs, starts and passes its tests, but no trackball was plugged in there. On 14 nothing has been tried

The tests use a [pretend trackball](../tests/pretend.swift) that keeps to the rules on this page. Where the page is wrong, so is the pretend one. If yours does something else, please open an issue. Say what you pressed and what `build/napectl status` shows.

## Worth a look

| | | Licence |
|---|---|---|
| [dobachi/NapeProConfiguration](https://github.com/dobachi/NapeProConfiguration/blob/main/docs/nape-pro-hid-protocol.md) | the messages up to firmware 1.2.5, in Japanese | MIT |
| [blue1st/NapeProHelper](https://github.com/blue1st/NapeProHelper) | changes layers with the app in front, on macOS and Windows | MIT |
| [themrsung/keyboard-troubleshooting](https://github.com/themrsung/keyboard-troubleshooting/tree/main/keychron/nape-pro-usb-settings) | the trackball on a Mac, by cable and by receiver | CC0 |
| [kir4che/nape-pro-viewer](https://github.com/kir4che/nape-pro-viewer) | shows what is on the trackball and writes nothing | MIT |
| [jprabadi-ship-it/NapeProFix](https://github.com/jprabadi-ship-it/NapeProFix) | the ball's shortcuts and scrolling on a Mac | MIT |
| [nvalis/nape_pro](https://github.com/nvalis/nape_pro) | a command line, and a close look at firmware 1.3.0. Its command is called `nape` too | none |
| [Yucky39/nape-hud](https://github.com/Yucky39/nape-hud) | layer, angle and speed on the screen, with long notes in Japanese | none |
| [CHBrianLiu/keychron-nape-pro-keymap-configurator](https://github.com/CHBrianLiu/keychron-nape-pro-keymap-configurator) | makes a file for the launcher out of YAML | none |

Where it says none, the author keeps all rights. Read those and link to them, but don't copy from them.
