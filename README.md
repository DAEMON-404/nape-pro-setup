# nape-pro-setup

Makes the buttons, the ball and the wheel of a Keychron Nape Pro do the everyday things on a Mac: copy and paste, apps, tabs, windows, screenshots.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/pictures/ring-dark.svg">
  <img src="docs/pictures/ring-light.svg" width="100%" alt="Press 02 and M1 on the trackball together and keep them down: a ring opens round the pointer. Roll the ball towards Mail and let go, and Mail opens. Turn the wheel for another page, where the link you copied turns into a code for the phone's camera.">
</picture>

What the buttons do is kept on the trackball. A small app in the menu bar does the rest: it shows the ring, the app switcher and the cheat sheet, and it gives the trackball other buttons when you go from a browser to a terminal. All of it comes from one text file that you can change, with lines such as `"04" = ["copy", "paste"]`.

This is a hobby project. Keychron didn't make it and doesn't support it. Keychron and Nape Pro are their names.

## Before you start

- **It writes to your trackball.** What is on it now is saved first, and `nape restore` puts that back.
- **The Mac** needs macOS 14 or newer and Apple's command line tools. If you don't have those, `xcode-select --install` gets them.
- **The trackball** has to be on its USB cable. Over the receiver or Bluetooth nothing can be changed, and the buttons don't follow the app in front. Go to the Finder before you pull the cable, and they are the ones for everyday apps. The wheel for the tabs, the live view, practice and the small picture for 02 need the cable too.
- **Its firmware** has to be 1.3.3, from November 2026, or newer. Only 1.3.3 has been tried. If yours is older, the script below says so and stops. [Keychron's launcher](https://launcher.keychron.com) has the update. It needs Chrome, Edge or Opera. Export your buttons there first, because an update can lose them.
- **This version hasn't been on a real trackball yet.** The private setup it was made from runs on one, and this one is tested with a pretend trackball. [Here is what was tried and what wasn't](docs/trackball.md#what-has-been-tried-and-on-what).

## Install

```bash
git clone https://github.com/DAEMON-404/nape-pro-setup ~/nape-pro-setup
~/nape-pro-setup/install.sh
```

The script compiles the app on your Mac. Then it asks how the trackball lies in front of you, which two buttons you want to click with, and which four apps you open most. It asks again before it writes to the trackball. At the end it says what to press first.

If your terminal doesn't know the command `nape` after that, the last lines of the script say what to do. Or type `~/nape-pro-setup/bin/nape` in its place.

Another folder is fine too, but not Desktop, Documents, Downloads or iCloud Drive. macOS keeps programs in the background out of those.

## The buttons

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/pictures/sheet-dark.png">
  <img src="docs/pictures/sheet-light.png" width="100%" alt="The cheat sheet: what each button does when you press and when you hold it, what the others do while 02 is held, and what two buttons do together. The table below has the same in words.">
</picture>

This is the cheat sheet, for clicking with M1 and M2. If you chose two others, some buttons have traded places, and yours says which.

Press **01 + 03** at the same moment and it comes up for the app you are in. Press them again and it is gone. Keep them down and you get it as a PDF. When your Mac is dark that is a dark one, and for printing there is `~/nape-pro-setup/made/cheat-sheet-light.pdf`.

- **Press or hold.** Most buttons have one thing for a press and another for a hold. A hold starts after 0.4 seconds.
- **The second set.** Keep **02** down and the others change: enter, backspace, new tab, address bar. The wheel is then the volume, and the pointer slows down for small targets. Let go of 02 before you click: until then M1 is enter.
- **Two together.** Press both at the same moment. With M1 you have to be exact, because M1 is the click, and a click shouldn't have to wait.

<details>
<summary>The same in words</summary>

| | Press | Hold | Press, with 02 held | Hold, with 02 held |
|---|---|---|---|---|
| **03** | Quick Look | + ball: scroll | backspace | delete word |
| **04** | copy | paste | cut | paste plain |
| **01** | back | + ball: spaces | address bar | find |
| **02** | spotlight | second set | | |
| **M1** | click | | enter | open copied link |
| **M2** | right click | switch apps | new tab | reopen tab |
| **the wheel** | scroll | | volume | |

| Together | Press | Hold |
|---|---|---|
| **M1 + M2** | enter | select all |
| **03 + M1** | escape | settings |
| **01 + M1** | undo | redo |
| **04 + M1** | play / pause | mute |
| **01 + M2** | next tab | + wheel: tabs |
| **03 + M2** | close | quit app |
| **01 + 03** | cheat sheet | the PDF |
| **01 + 04** | screenshot area | screenshot tools |
| **04 + M2** | Safari | Mail |
| **03 + 04** | Notes | Messages |
| **02 + M1** | the ring | |

"+ ball" means: keep the button down and roll. With 01, up shows all windows, down shows the windows of the app you are in, and left and right change the space.

</details>

### Two of them follow the app in front

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/pictures/modes-dark.svg">
  <img src="docs/pictures/modes-light.svg" width="100%" alt="What 03 and 01 do in everyday apps (Quick Look, back), in a browser (middle click, back), where you write (backspace, undo) and in a terminal (last command, new tab), and which apps count as which">
</picture>

If an app isn't in the right group, `nape use browser Arc` moves it.

### The ring

Keep **02 + M1** down and it opens round the pointer. Roll the ball towards something and let go. The wheel turns to the next page. Let go without rolling and it stays open for a click.

<img src="docs/pictures/rings.png" width="80%" alt="The four pages of the ring. Apps: Finder, Safari, Mail, Messages, Notes, Calendar, Music, System Settings. Places: Home, Desktop, Downloads, Documents, Applications, Pictures, Movies, Music. Link: open it, to the phone, older copies, in English. Trackball: cheat sheet, live view, settings, practice.">

### The app switcher

Keep **M2** down. The open apps come up at the pointer with the last one already picked, so letting go takes you back to it. Turn the wheel or roll the ball for another.

<img src="docs/pictures/switcher.png" width="100%" alt="The app switcher: the open apps in a row, with Safari picked and the number of unread messages on Mail and Messages">

### The tabs

Keep **01 + M2** down and turn the wheel. Each step is the next tab or the one before. Let go on the one you want. If your browser shows a list of recent tabs for Control-Tab, the list stays until you let go. A quick press of the two is the next tab.

### Getting used to it

<img src="docs/pictures/live.png" width="43.5%" alt="The live view: the trackball on the screen, two buttons filling up, and what they do"> <img src="docs/pictures/practice.png" width="54.5%" alt="Practice: it asks for delete word and shows which buttons that is">

- `nape live` puts the trackball on the screen and says what each press does.
- `nape practice` names something and waits for you to press it. What you miss comes back sooner, and a wrong press does no harm.
- Keep 02 down without pressing anything else, and a small picture shows what the others do now.

## Make it yours

`nape edit` opens `settings.toml`. Save it, and it is in use a moment later. If there is a mistake in it, you see a sentence about it, and the old settings stay in use.

```toml
[everyday]
"04" = ["copy", "paste"]                        # a press, a hold
"03" = ["Quick Look: space", "ball scrolls"]    # what the cheat sheet calls it, and the key

[together]
"03+04" = ["open Notes", "open https://example.com"]
"01+04" = "cmd+shift+4"

[ring.Places]
right = "open ~/Downloads"
```

The usual changes are in the menu bar too, and they have a command each:

| In a terminal | |
|---|---|
| `nape use writing Slack` | which buttons an app gets |
| `nape open 04+M2 Arc` | which app two buttons open |
| `nape speed 1200` | the speed of the pointer, from 400 to 4000 |
| `nape actions` | everything a button can do |
| `nape undo` | back to before the last change |
| `nape setup --fresh` | the questions from the start again |

The [recipes](docs/recipes.md) have parts to copy: moving windows, screenshots, Raycast and Alfred, Apple's Shortcuts, commands of your own, a layout for the left hand, and one with six plain buttons and nothing else.

The letters on a keyboard are in other places in other countries. `nape setup` looks up which layout you have, so that undo is undo on a French Mac as well.

## What it changes, and how to get back

| What | Where | Back with |
|---|---|---|
| buttons, pointer speed and angle | on the trackball | `nape restore` |
| an app that starts when you log in | `~/Library/LaunchAgents/io.github.daemon-404.nape-pro-setup.plist` | `uninstall.sh` |
| the command `nape` | a link in a folder where your terminal looks for commands. If something there is called `nape` already, that stays and there is no link | `uninstall.sh`. If you added a line to `~/.zshrc` for it, take that one out yourself |
| where its windows were, and how practice went | `~/Library/Preferences/io.github.daemon-404.nape-pro-setup.plist` | `uninstall.sh` |
| everything else | the folder that you cloned, with your settings and the backups in it | throw the folder away |

`~/nape-pro-setup/uninstall.sh` asks whether to put back what was on the trackball before, stops the app and takes away what it put on your Mac. If the trackball is as it was, you can delete the folder after that. If not, keep it: what was on the trackball before is only in there.

One thing to know about: whenever the buttons change with the app, the trackball also saves that in its own memory. Keychron doesn't say how often that can be done. If you would rather not have it, write `on = false` under `[follow]` in `settings.toml`, and you get the buttons for everyday apps everywhere. Keeping **01 + M2** down for the tabs and `nape practice` still save it.

## Permissions and privacy

The app asks for no permission. It can't see what is on the screen or what you type, apart from Control, Shift, Option and Command: macOS tells every app when one of those goes down.

It knows which buttons of the trackball are down and where the pointer is. It asks macOS which apps are open and which one is in front, which of them have a window on the screen, what number an app shows in the Dock, and how long ago you last pressed or scrolled something. It doesn't learn what is in a window or which key it was.

It looks at the clipboard only when you do something with the link you copied, or start one of your own shortcuts, which gets that link. macOS may ask you about that the first time.

It sends nothing anywhere. If you open a web address from a button or the ring, your browser goes there, and some places on the Link page tell that website which link you copied.

One command does need a permission. `nape test` shows what the trackball types, so your terminal has to be switched on under Input Monitoring for it. Nothing else here uses that.

## When something is off

`nape` on its own says what is wrong and what to do about it.

- **The pointer goes the wrong way.** The trackball can't feel how it lies. Set `side` in `settings.toml`. `nape setup --fresh` asks for it again too, but it starts from the default settings, and yours are then in `settings.toml.before`.
- **The buttons don't change with the app.** They need the cable for that, and **Follow the app in front** has to be ticked in the menu. While the cable is in, `nape` says which ones are on.
- **Two buttons do two things instead of one.** They have to go down at the same moment. `nape live` shows what the trackball made of it.
- **A button does something odd in one app.** The buttons send ordinary shortcuts, and that app has another use for this one.
- **Keychron's launcher can't connect.** Close the live view, practice and `nape test` first: they keep asking the trackball.
- **You changed something in the launcher.** `nape apply` names it and leaves it alone. `nape apply --over` puts `settings.toml` back in its place.
- **The trackball forgot everything**, after a reset or an update. `nape apply` puts it all back.
- **A key on another keyboard sets something off.** The trackball uses F13 and F16 to F20 to talk to the app, and the app can't tell who pressed them. While it runs, no other app gets these keys.
- **A click or a key stays down.** Pull the cable out, wait ten seconds, plug it in again.

## How it works

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/pictures/parts-dark.svg">
  <img src="docs/pictures/parts-light.svg" width="100%" alt="lib/build.py checks settings.toml and makes three files of it. napectl writes one to the trackball, Nape.app reads the second, and lib/sheet.py draws the third as the cheat sheet. The trackball sends shortcuts to the app in front and keys of its own to Nape.app, which tells the trackball the mode for the app in front.">
</picture>

The three arrows between the trackball, Nape.app and the app in front are what happens while you use it. The others are what happens when you change something.

There are no packages to install and nothing gets downloaded. The app and `napectl` are Swift, the rest is Python and runs with the one that comes with Apple's tools. [docs/trackball.md](docs/trackball.md) says how the trackball behaves and how to talk to it, for anybody who wants to build something else. It also lists what other people have made.

`tests/run` tries all of it in a minute or two, with a pretend trackball and in a home folder of its own. It doesn't touch yours.

## Licence

[MIT](LICENSE). The fonts, Archivo and DM Mono, are under the [SIL Open Font License](fonts/LICENSE.txt), and [tomli](lib/vendor/tomli) is under the MIT licence too.
