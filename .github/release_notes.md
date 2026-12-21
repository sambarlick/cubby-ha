First public release of the Cubby integration for Home Assistant.

## Features

- Set up from the UI with Cubby's address and token, with reconfigure and re-authentication support
- Each child appears as a device, and children added or removed in Cubby follow automatically
- Sensors for time left, time used today, learning today and status
- A Playing sensor that is on while a game or site is open
- Pause switch, plus Add 15 and Add 30 minutes buttons for today
- Number boxes for weekday and weekend limits and for learning before games
- Opening and closing times
- `cubby.add_time` action for adding any number of minutes

## Install

Add this repository to HACS as a custom repository with the type Integration, or copy `custom_components/cubby` into your config folder.
