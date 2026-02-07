# PricePulse - Required Views

## 1. Dashboard (`/dashboard/`)
- **Purpose**: Display a list of tracked products.
- **Context**: 
    - `products`: Queryset of `Product.objects.filter(user=request.user)`.
- **Features**:
    - Show product image, title, current price, target price.
    - Status indicator (is_active).
    - Link to "Product Details" (implied, maybe with chart).
    - "Add Product" button.

## 2. Add Product (`/add/`)
- **Purpose**: Form to add a new product.
- **Form Fields**: `url`, `target_price`.
- **Logic**:
    - On submit, fetch initial metadata (title, image, current price) using `PriceScraper` immediately (synchronous or async task waiting).
    - Create `Product` instance.
    - Redirect to Dashboard.

## 3. Delete Product (`/delete/<int:pk>/`)
- **Purpose**: Remove a product from tracking.
- **Logic**:
    - Confirm deletion (modal or separate page).
    - `product.delete()`.
    - Redirect to Dashboard.

## 4. Product Detail (Optional but recommended)
- **Purpose**: Show price history chart.
- **Context**: `product`, `history` (PriceHistory queryset).
- **Features**: Chart.js integration using `history` data.
