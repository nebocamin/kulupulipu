# Changelog

## kulupulipu 0.1.1

- Groups: Role in the member list writes the address into Admins / Mods of the group's settings, like typing it there, so /admin and /mods list it and it stays when the person leaves. A role given in the chat with /usermode is replaced.
- Groups: removing or banning an admin or mod also takes the address out of Admins / Mods (fwdsvc makes everyone listed there a member again at every start).
- Header fits seven tabs; on phones the tabs take two rows.

## kulupulipu 0.1.0

Based on nomad-server 0.1.4 by fr33n0w.

- Renamed to kulupulipu: command `kulupulipu`, data in `~/.kulupulipu`, web UI on port 8485, own logo. Runs next to nomad-server.
- Autoscan and Import also find the nodes of a nomad-server in `~/.nomad-server`.
- Screenshots of the kulupulipu UI, with the Groups tab.
- Web UI with relative links: it also works behind a reverse proxy in a sub-path (e.g. YunoHost, `https://domain/kulupulipu/`).
- Added Groups tab: LXMF group chats with reticulum-group-chat (fwdsvc).
- One fwdsvc process per group, restarted when it stops; no Reticulum setup needed (built-in bridge).
- Install or update fwdsvc from the UI (checksum checked).
- Members, roles, bans, description, pins and history managed from the UI.
- Groups in --status and in the Logs tab filter.

## nomad-server history

## 0.1.4

- Fixed Enabled box not stopping node.
- Added --start-node, --stop-node, --restart-node, --announce.
- Node id shown in --status.
- Connections history folded by default.
- Save buttons light up on changes.
- Added unsaved changes reminder.
- Added --memory diagnostics.
- Restart hint only when needed.
- Plugin field empty by default.

Thanks to Cascafico for the bugs found in 0.1.3.

## 0.1.3

- Added Windows exe: CLI and APP.
- Added app window with pywebview.
- Dark theme by default.
- Advanced mode saved in server.cfg.
- Import errors shown in the dialog.
- Autoscan finds nodes inside venvs.
- Autoscan skips nomad-server's own folder.
- First password only from the server.
- Closed links stay in Live a minute.
- Added incoming connections history.
- Fixed "via None" on links.
- --set-password applies without restart.
- Added Trust local network option.

## 0.1.2

- Added Import existing node.
- Added autoscan of old nodes.
- Added folder explorer for import.
- Added import from a remote browser.
- Renamed Restore from nS backup.
- Stopped nodes show pages and files.
- Nodes announced again after rnsd restarts.
- Honeypots: up to 3 addresses.
- Same peer on every address: caught.
- New honeypots answer with the maze.
- Added hops and interface of links.
- Stats: All nodes added up.
- Added Reload button.
- Bait files text: listed as a crawler.
- Renamed Also catch crawler-like visitors.

## 0.1.1

- Maze answers: pages, files or both.
- Maze never refused, no rate limit.
- Trap pages shown as traps.
- Peer list: newest or oldest first.
- Up to 60 pages per connection.
- Honeypot lists: Export as text.
- One row per peer on all honeypots.
- Maze pages and files listed by name.
- Honeypot stats with a chart.
- Added slow maze.
- Added install guide PDF.
- Stats periods: 1 hour to 90 days.
- Known crawlers: what each one took.
- Added Release from maze.
- Known crawlers: Clear list.

## 0.1.0

- First release.
