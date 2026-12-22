# Cubby for Home Assistant

Parental controls for a self-hosted Cubby server.

## Install

### With HACS

1. In HACS, open the menu and choose Custom repositories.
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
| Time left | Minutes usable now. 0 when closed, used up or on a break. With no limit, counts to closing time |
| Time used today | Minutes, with the last 7 days as the `history` attribute |
| Games today, Learning today, Emby today, YouTube today | Minutes per category, each with its last 7 days as `history`. Emby and YouTube appear once they're set up in Cubby |
| Status | Open, paused, time used up, on a break, closed, not open yet |
| Using now | Nothing, games, learning, Emby or YouTube |
| Break left | Minutes, in play-then-break mode |
| Playing | On while a game, site or video is open |
| Pause all | Switch. Stops everything |
| Pause games, Pause Emby, Pause YouTube | Switches. Stop one category; learning stays open |
| Add 15 / Add 30 minutes | Today only. In play-then-break mode they also end a break |
| Level | Little, middle or big. Sets difficulty and starting games |
| Time limit | Daily limit, or play then a break |
| Weekday limit, Weekend limit | Minutes, for the daily limit. 0 means no limit |
| Play before a break, Break length | Minutes, for play then a break |
| Opens, Closes | Opening hours. Opens has to be before Closes |
| Learning before games | Minutes. 0 turns it off |

The server also appears as its own device, with a **Server** update entity. It shows the version
Cubby is running and, every 3 hours, whether new images are waiting. **Install** asks Cubby's
updater to pull and restart them. This needs `UPDATE_TOKEN` set in Cubby's `.env`.

Settings are number boxes, not sliders. Older Cubby servers get the entities they support.

## Action: `cubby.add_time`

```yaml
action: cubby.add_time
data:
  device_id: YOUR_DEVICE_ID
  minutes: 10
```

Extra time also works outside opening hours.
