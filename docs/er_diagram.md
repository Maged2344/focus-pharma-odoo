# ER Diagram

```mermaid
erDiagram
    RES_COMPANY ||--o{ FOCUS_BRANCH : owns
    STOCK_WAREHOUSE ||--o{ FOCUS_BRANCH : serves
    RES_PARTNER ||--o{ FOCUS_BRANCH : contacts
    RES_USERS ||--o{ FOCUS_BRANCH : manages
    FOCUS_BRANCH ||--o{ POS_SESSION : operates
    FOCUS_BRANCH ||--o{ STOCK_PICKING : transfers
    RES_PARTNER ||--o{ ACCOUNT_MOVE : receives
    PRODUCT_PRODUCT ||--o{ STOCK_LOT : tracked_by
    STOCK_LOT ||--o{ STOCK_QUANT : held_as
```

## Phase 1 Entities

The first implemented custom entity is `focus.branch`. Later phases will add insurance, replenishment, redistribution, KPI, audit, and API entities according to approved phase scope.
