# 2. ER Diagram

```mermaid
erDiagram
    USER ||--o| DRIVER : "is a (role = driver)"
    USER ||--o{ RIDE : books
    DRIVER ||--o{ RIDE : accepts

    USER {
        bigint id PK
        string name
        string email UK
        string phone
        string role "user | driver | admin"
        decimal wallet_balance
        string password "PBKDF2 hash"
    }
    DRIVER {
        bigint id PK
        bigint user_id FK
        string vehicle_type "bike | auto | sedan | suv"
        string vehicle_name
        string vehicle_number UK
        string vehicle_color
        string licence_number UK
        bool is_available
        bool is_verified
        float current_lat
        float current_lng
        decimal rating
        int total_rides
        decimal total_earnings
    }
    RIDE {
        bigint id PK
        bigint passenger_id FK
        bigint driver_id FK "nullable"
        string pickup_address
        float pickup_lat
        float pickup_lng
        string drop_address
        float drop_lat
        float drop_lng
        string vehicle_type
        decimal distance_km
        int duration_min
        decimal fare
        string status "requested | accepted | in_progress | completed | cancelled"
        string otp "4 digits"
        string payment_method "cash | card | wallet"
        string payment_status "pending | completed"
        int rating "1-5"
    }
```
