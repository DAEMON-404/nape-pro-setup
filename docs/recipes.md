# Recipes

Things to paste into `settings.toml`, a block for each idea.

`nape edit` opens your settings. Put the block in and save. It is in use a moment later, and `nape undo` takes it back.

A part such as `[everyday]` can be in the file only once:

- **You have it already.** Replace the lines that the block has too, add the ones that are missing, and leave the rest.
- **It is new.** Paste it at the end of the file.
- **The block says `# instead of`.** Delete those parts first. `[mode]` and `[ring]` stand for all the parts whose names begin that way.

The buttons are those of the default settings, where M1 clicks and M2 is the right click. If you chose others in `nape setup`, look on your cheat sheet for a button that you can spare.

A test puts every block on this page into the default settings, so they are all accepted. The links to other apps come from their makers' own pages or from the apps themselves. Not every one of them has been tried.

## Moving windows

### With Raycast or Rectangle

A Mac lets no program move windows without a permission, and Nape doesn't ask for one. So it passes `window left half` on to Raycast, Rectangle or Rectangle Pro, if you have one of them. Raycast asks about each of these the first time. Tell it to always allow it.

As a page of the ring, which `nape setup` adds by itself when it finds one of those apps:

```toml
[ring.Window]
up           = "window maximize"
"up right"   = "window top right"
right        = "window right half"
"down right" = "window bottom right"
down         = "window center"
"down left"  = "window bottom left"
left         = "window left half"
"up left"    = "window top left"
```

On buttons, while 02 is held. The pair is for a second screen:

```toml
[second_set]
"03" = ["window left half", "window first two thirds"]
"04" = ["window right half", "window last two thirds"]
"01" = ["window maximize", "window restore"]

[together]
"03+04" = ["window next display", "window previous display"]
```

### With macOS alone

macOS 15 and newer can do it too: Window > Move & Resize in the menu bar. The shortcuts that it comes with can't go on a button. All of them need the Globe key (fn), and the trackball has no such key.

So give it shortcuts of your own, in System Settings > Keyboard > Keyboard Shortcuts > Windows. If your Mac has no Windows there, choose App Shortcuts, then All Applications, and type the title of the menu in your Mac's language: `Window->Move & Resize->Left`, or `Window->Fill`. Then put the same shortcuts here:

```toml
[second_set]
"03" = "Left half: ctrl+opt+left"
"04" = "Right half: ctrl+opt+right"
"01" = "Fill: ctrl+opt+up"
```

### With Loop

Loop listens to links from version 1.3 on.

```toml
[ring.Window]
up         = "Fill: open loop://direction/maximize"
"up right" = "Next screen: open loop://screen/next"
right      = "Right half: open loop://direction/right"
down       = "Center: open loop://direction/center"
left       = "Left half: open loop://direction/left"
```

## Raycast or Alfred instead of Spotlight

Both open with Option-Space, unless you gave them another shortcut.

```toml
[everyday]
"02" = ["Raycast: opt+space", "second set"]
```

## Clipboard history

macOS 26 and newer have one, inside Spotlight. It takes two shortcuts, one after the other, and a button sends only one. So press the button for Spotlight first and this one after it. The first time, macOS asks whether you want a history.

```toml
[second_set]
"03" = "Clipboard: cmd+4"
```

Raycast has a link for its own. (Any command of Raycast has one: look for Copy Deeplink.)

```toml
[second_set]
"04" = ["cut", "Clipboard: open raycast://extensions/raycast/clipboard-history/clipboard-history"]
```

For any other clipboard app, write its shortcut there.

## Screenshots

Both of these ask once whether they may be opened by links. If you said no, it is a setting: "Allow URL scheme API" in CleanShot X, "Enable deep links" in Shottr.

CleanShot X, version 4.4 or newer:

```toml
[together]
"01+04" = ["Screenshot: open cleanshot://capture-area", "All in one: open cleanshot://all-in-one"]

[ring.CleanShot]
up    = { do = "open cleanshot://capture-window", label = "A window", symbol = "macwindow" }
right = { do = "open cleanshot://record-screen", label = "Record", symbol = "record.circle" }
down  = { do = "open cleanshot://capture-text", label = "Read the text", symbol = "text.viewfinder" }
left  = { do = "open cleanshot://open-history", label = "Older ones", symbol = "clock.arrow.circlepath" }
```

Shottr, version 1.8 or newer:

```toml
[together]
"01+04" = ["Screenshot: open shottr://grab/area", "Read the text: open shottr://ocr"]
```

## Something you made yourself

### Apple Shortcuts

`shortcut` and its name runs one of yours. It gets the link that you copied.

```toml
[ring.Link]
"down right" = "Save it: shortcut Save for later"
```

### Alfred

The workflow needs an External Trigger with its URL Handler switched on. Put in the workflow's bundle id and the trigger's id. This works from Alfred 5 on.

```toml
[ring.Link]
"down left" = "My workflow: open alfred://runtrigger/com.example.workflow/start/?argument=$LINK"
```

### BetterTouchTool

Switch on "Allow scripting BetterTouchTool" in its settings, under Scripting. It asks once more the first time. A space in the name is written `%20`.

```toml
[together]
"03+04" = "My trigger: open btt://trigger_named/?trigger_name=My%20trigger"
```

## Commands

`run` opens a terminal window and runs the command in it. `"$LINK"`, with its quotes, is the link that you copied. A line with double quotes in it needs single ones around it.

```toml
[run]
terminal = "Terminal"

[ring.Commands]
up    = "What is busy: run top"
right = 'Download it: run cd ~/Downloads && curl -LO "$LINK"'
down  = 'Get the project: run cd ~ && git clone "$LINK"'
```

What your terminal does before it runs one, by what its own code and settings say:

| `terminal =` | |
|---|---|
| `"Terminal"`, `"WezTerm"` | runs it |
| `"Warp"` | runs it, in versions from May 2026 on |
| `"iTerm"` | asks, and you can tell it not to ask again |
| `"kitty"` | asks every time from version 0.41 on, unless you change `confirm-always` in its `launch-actions.conf` |
| `"Ghostty"` | asks every time from version 1.2 on |
| `"Alacritty"` | can't open them |

## The link you copied

`$LINK` stands for it in any address. After a `?` or a `#` the app encodes it, so that its own `?` and `&` don't get in the way. Before one it goes in as it is.

All of these tell somebody else's website which link you copied. (`"qr code"` and `"open copied link"` don't: the app does those by itself.)

```toml
[ring.Link]
"up right"   = { do = "open https://web.archive.org/web/2/$LINK", label = "Newest copy", symbol = "clock" }
"down right" = { do = "open https://www.printfriendly.com/print?url=$LINK", label = "To print", symbol = "printer" }
"down left"  = { do = "open https://hn.algolia.com/?q=$LINK", label = "Talk about it", symbol = "bubble.left.and.bubble.right" }
left         = { do = "open https://translate.google.com/translate?sl=auto&tl=de&u=$LINK", label = "In German", symbol = "character.bubble" }
```

The next one saves a copy of the page at the Internet Archive. That publishes the link, and everybody can read the copy. Keep it away from anything private.

```toml
[ring.Link]
"up left" = { do = "open https://web.archive.org/save/$LINK", label = "Save for everybody", symbol = "archivebox" }
```

## For one kind of work

There is room for three modes, so each of these takes the place of one. An app can be in one mode only.

### Code

These shortcuts are the same in all four editors.

```toml
# instead of [mode.Writing]

[mode.Code]
apps = ["Visual Studio Code", "Cursor", "Zed", "Sublime Text"]
"03" = ["Go to file: cmd+p", "Commands: shift+cmd+p"]
"01" = ["Go back: ctrl+-", "Definition: f12"]
```

### Xcode

```toml
# instead of [mode.Writing]

[mode.Xcode]
apps = ["Xcode"]
"03" = ["Run: cmd+r", "Build: cmd+b"]
"01" = ["Open quickly: shift+cmd+o", "Definition: ctrl+cmd+j"]
```

### Design

03 has one action here, so its hold stays what it was: the ball scrolls.

```toml
# instead of [mode.Terminal]

[mode.Design]
apps = ["Figma"]
"03" = "Zoom to fit: shift+1"
"01" = ["Group: cmd+g", "Frame: opt+cmd+g"]
wheel = "zoom"
```

### Video

The wheel goes from frame to frame.

```toml
# instead of [mode.Terminal]

[mode.Video]
apps = ["Final Cut Pro", "iMovie"]
"03" = "Play: space"
"01" = ["Split: cmd+b", "undo"]
wheel = ["right", "left"]
```

## Another hand, another side

`nape setup --fresh` asks again how the trackball lies and which two buttons you click with, and moves everything else along. It starts from the default settings and keeps your old file as `settings.toml.before`. By hand it goes like this.

M1 and M2 are on the left as you look at it. (If there is an `angle` in that part, take it out. It counts more than the side.)

```toml
[trackball]
side = "left"
```

Left-handed, with the click under the other finger: M1 and M2 trade places everywhere.

```toml
# instead of [everyday], [second_set] and [together]

[everyday]
"M2" = "click"
"M1" = ["right click", "switch apps"]
"04" = ["copy", "paste"]
"02" = ["spotlight", "second set"]
"03" = ["Quick Look: space", "ball scrolls"]
"01" = ["back", "spaces: ball shortcuts"]

[second_set]
"M2" = ["enter", "open copied link"]
"M1" = ["new tab", "reopen tab"]
"04" = ["cut", "paste plain"]
"03" = ["backspace", "delete word"]
"01" = ["address bar", "find"]
wheel = "volume"

[together]
"M1+M2" = ["enter", "select all"]
"03+M2" = ["escape", "settings"]
"01+M2" = ["undo", "redo"]
"04+M2" = ["play / pause", "mute"]
"01+M1" = ["next tab", "switch tabs"]
"03+M1" = ["close", "quit app"]
"01+03" = ["cheat sheet", "cheat sheet pdf"]
"01+04" = ["screenshot area", "screenshot tools"]
"04+M1" = ["open Safari", "open Mail"]
"03+04" = ["open Notes", "open Messages"]
"02+M2" = "ring"
```

## Less of everything

### Six buttons

One thing on each, one hold, no pairs and no ring. A click has nothing to wait for.

```toml
# instead of [everyday], [second_set], [ball], [together], [mode] and [ring]

[everyday]
"M1" = "click"
"M2" = "right click"
"04" = ["copy", "paste"]
"02" = "enter"
"03" = "backspace"
"01" = "undo"
```

### Without the second set

Nothing has to be held for another button to change. Most of what the second set did is on pairs instead, with both buttons pressed at the same moment. You lose the slower pointer and the volume on the wheel, and the copied link is opened from the ring.

```toml
# instead of [second_set]

[everyday]
"02" = ["enter", "spotlight"]

[together]
"02+04" = ["cut", "paste plain"]
"02+M2" = ["new tab", "reopen tab"]
"02+03" = ["backspace", "delete word"]
"01+02" = ["address bar", "find"]
```
