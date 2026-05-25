# MotoSpare Marketplace (Flask + SQLite)

MotoSpare Marketplace is a full-stack web application developed for buying and selling automobile spare parts online.

The platform provides a role-based system where Buyers can purchase products, Sellers can manage listings, and Admin can monitor platform activities.

---

## Features

### Buyer Module
- User Registration & Login
- Browse Spare Parts
- Product Search & Filters
- Add to Cart
- Cash on Delivery (COD) Checkout
- Order Tracking
- Profile Management

### Seller Module
- Seller Registration
- Seller Dashboard
- Upload Products
- Manage Product Listings
- View Uploaded Products

### Admin Module
- Admin Dashboard
- Monitor Buyers & Sellers
- View Product Listings
- Track Orders & Platform Activity

---

## Technologies Used

### Frontend
- HTML5
- CSS3
- JavaScript
- Jinja Templates

### Backend
- Python
- Flask Framework

### Database
- SQLite

---

## Project Structure

```text
MotoSpare-Marketplace/
│
├── app.py
├── database.py
├── requirements.txt
├── .gitignore
│
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── login.html
│   ├── register.html
│   ├── products.html
│   ├── cart.html
│   ├── checkout.html
│   ├── orders.html
│   ├── seller_dashboard.html
│   └── admin_dashboard.html
│
├── static/
│   ├── css/
│   ├── js/
│   └── images/
```

---

## Installation & Setup

### Clone Repository

```bash
git clone https://github.com/YOUR_USERNAME/MotoSpare-Marketplace-Flask.git
```

### Navigate into Project

```bash
cd MotoSpare-Marketplace-Flask
```

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Run Application

```bash
python app.py
```

---

## User Roles

| Role | Access |
|------|------|
| Buyer | Browse products, Cart, Orders |
| Seller | Upload & Manage Products |
| Admin | Monitor Users, Products, Orders |

---

## Key Functionalities

- Role-Based Authentication
- Product Management
- Shopping Cart System
- COD Payment Method
- Order Management
- Session Handling
- SQLite Database Integration
- Admin Activity Monitoring

---

## Future Enhancements

- Online Payment Gateway Integration
- Product Recommendation System
- Delivery Tracking
- Email Notifications
- Mobile Responsive Enhancements

---

## Security Notes

Sensitive files such as:

- `.env`
- `database.db`
- API Keys
- Runtime Logs

are excluded from GitHub using `.gitignore`.

---

## Author

**Ayush Singh**

Academic Major Project  
Built using Flask + SQLite.
