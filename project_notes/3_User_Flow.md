# 3. User Flow – Ride Lifecycle

```mermaid
sequenceDiagram
    participant P as Passenger
    participant S as Django server
    participant D as Driver

    D->>S: PUT /api/drivers/availability/ (online)
    D-->>S: WebSocket /ws/drivers/
    P->>S: POST /api/rides/estimate/
    P->>S: POST /api/rides/book/
    S-->>D: new_ride_request
    D->>S: PUT /api/rides/{id}/accept/
    S-->>D: request_removed (other drivers)
    S-->>P: ride_status_changed: accepted (+ OTP shown on screen)
    D-->>S: update_location (WebSocket)
    S-->>P: driver_location
    P->>D: tells OTP after boarding
    D->>S: PUT /api/rides/{id}/start/ {otp}
    S-->>P: ride_status_changed: in_progress
    D->>S: PUT /api/rides/{id}/complete/
    S-->>P: ride_status_changed: completed
    P->>S: PUT /api/rides/{id}/pay/
    P->>S: PUT /api/rides/{id}/rate/
```

## Status rules

| From | To | Who | Condition |
|---|---|---|---|
| – | requested | passenger | no other active ride; wallet has enough balance if paying by wallet |
| requested | accepted | verified driver | same vehicle type, driver has no active ride |
| accepted | in_progress | assigned driver | correct 4-digit OTP |
| in_progress | completed | assigned driver | wallet rides are debited automatically |
| requested / accepted | cancelled | passenger or assigned driver | – |
