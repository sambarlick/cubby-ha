Answer requests and devices from a dashboard.

## New

- Answer a request action (`cubby.answer_request`): yes or no to a child's request, by its id from the Waiting requests sensor
- Answer a device action (`cubby.answer_device`): Approve or Not this one for a waiting device, by its id from the Devices waiting sensor

## Changed

- However something is answered (a notification button, these actions, or Cubby's own grown-ups' page), its notification clears on every phone it went to
- When an answer fails, the message about it now also clears from every phone after 10 minutes
