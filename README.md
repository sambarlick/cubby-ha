# Cubby for Home Assistant

Parental controls for a self-hosted Cubby server.

## Install

### With Marketplace

1. In Marketplace, open the menu and choose Custom repositories.
2. Add `https://github.com/sambarlick/cubby-ha` with the type Integration.
3. Download Cubby, then restart Home Assistant.

### By hand

1. Copy `custom_components/cubby` into your config's `custom_components` folder.
2. Restart Home Assistant.

## Set up

1. Go to Settings > Devices & services > Add integration > Cubby.
2. Enter Cubby's address and the `HA_TOKEN` value from its `.env` file.

Each child appears as a device. Children added or removed in Cubby follow within 30 seconds.

## What each child gets

| Entity | Notes |
|---|---|
| Time remaining | Minutes usable now. 0 when closed, used up or on a break. With no limit, counts to closing time |
| Time used today | Minutes, with the last 7 days as the `history` attribute |
| Games today, Learning today, Emby today, YouTube today | Minutes per category, each with its last 7 days as `history`. Emby and YouTube appear once they're set up in Cubby |
| Status | Open, paused, time used up, on a break, closed, not open yet |
| Playing now | The game, lesson, film or video open now, or Nothing. Attributes: `category` (Games, Make, Learning, Explore, Emby or YouTube), `tile`, `since` |
| Break remaining | Minutes, in play-then-break mode |
| Playing | On while a game, site or video is open |
| Pause all | Switch. Stops everything |
| Pause games, Pause Emby, Pause YouTube | Switches. Stop one category; learning stays open |
| Time: add 15 / Time: add 30 minutes | Today only. In play-then-break mode they also end a break |
| Time: remove 15 minutes | Takes back time added by mistake. Time left never goes below 0 |
| Level | Little, middle or big. Sets difficulty and starting games |
| Time limit | Daily limit, or play then a break |
| Weekday limit, Weekend limit | Minutes, for the daily limit. 0 means no limit |
| Play before a break, Break length | Minutes, for play then a break |
| Time: begin, Time: end | Opening hours. Begin has to be before end |
| Learning before games | Minutes. 0 turns it off |
| Can ask for more time | Switch. Lets the child ask for more time when it runs out |

The server also appears as its own device, with a **Server** update entity. It shows the version
Cubby is running and, every hour, whether new images are waiting. Check for updates in
Settings > Updates asks Cubby to look straight away. **Install** asks Cubby's
updater to pull and restart them. This needs `UPDATE_TOKEN` set in Cubby's `.env`.

The server device also has **Waiting requests** (asks for more time, games and game ideas) and
**Devices waiting** (new devices waiting to be let in). Each counts what's waiting, with the list in
its `items` attribute.

Settings are number boxes, not sliders. Older Cubby servers get the entities they support.

## Notifications

Phones with the Home Assistant app can get notifications with buttons. Set them up in
Settings > Devices & services > Cubby > Configure.

| Notification | Buttons |
|---|---|
| A child asks for more time | Approve, No, View |
| A child asks for a game from the Store | Approve, No, View |
| A child has a game idea | Approve, No, View |
| A new device wants to use Cubby | Approve, Not this one, View |
| Wrong grown-up PIN on a new device | View |
| Time nearly up (off at first) | Add, View |

- Each kind can be turned off on its own.
- Buttons answer through Home Assistant, so they work away from home whenever Home Assistant does.
- View opens Cubby's grown-ups' page. Set **Address for View** to an address the phone can reach.
- A notification clears from every phone once it's answered: by a button, an action, or on Cubby's own page (within 30 seconds).
- Approve and Add give the minutes set in Configure.

Asking for more time needs a Cubby server from December 2026 or later.

## Actions: `cubby.answer_request` and `cubby.answer_device`

Answer what's waiting from a dashboard or an automation. Ids come from the `items` attribute
of Waiting requests and Devices waiting. The notification clears on every phone.

```yaml
action: cubby.answer_request
data:
  request: 12
  answer: "yes"        # or "no"
```

```yaml
action: cubby.answer_device
data:
  device: 3
  answer: approve      # or not_this_one
```

## Action: `cubby.add_time`

```yaml
action: cubby.add_time
data:
  device_id: YOUR_DEVICE_ID
  minutes: 10
```

Extra time also works outside opening hours.
