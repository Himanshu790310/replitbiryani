# Biryani Club

## Overview

Biryani Club is a comprehensive web-based food delivery platform specializing in Indian cuisine, particularly biryani. The application provides a full-featured restaurant management system with customer ordering, admin dashboard, delivery management, and user authentication. Built with Flask and SQLAlchemy, it offers a modern web interface with responsive design and includes features like UPI payment integration, order tracking, and user role management.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Backend Architecture
- **Framework**: Flask-based web application with modular architecture
- **Database**: SQLAlchemy ORM with support for both SQLite (development) and PostgreSQL (production)
- **Authentication**: Session-based authentication with password hashing using Werkzeug
- **Rate Limiting**: Flask-Limiter for API protection with memory-based storage
- **Error Handling**: Custom error pages (403, 404, 500) with user-friendly messaging

### Data Models
- **User Management**: Multi-role system supporting customers, delivery personnel, and administrators
- **Menu System**: Hierarchical menu structure with categories, pricing, and inventory management
- **Order Processing**: Complete order lifecycle management with status tracking and customer information
- **Review System**: Customer feedback and rating system for menu items

### Frontend Architecture
- **Templating**: Jinja2 templates with base template inheritance
- **Styling**: Bootstrap 5 with custom CSS and glass-morphism design patterns
- **Animations**: AOS (Animate On Scroll) library for smooth user interactions
- **Icons**: Font Awesome integration for consistent iconography
- **Responsive Design**: Mobile-first approach with adaptive layouts

### Security Features
- **Access Control**: Role-based decorators for admin and delivery personnel routes
- **Input Validation**: Server-side validation with CSRF protection
- **Rate Limiting**: Request throttling to prevent abuse
- **Password Security**: Hashed passwords with secure session management

### Business Logic
- **Order Management**: Complete order workflow from cart to delivery
- **Payment Integration**: UPI QR code generation for seamless payments
- **Inventory Control**: Real-time stock management and availability tracking
- **Analytics**: Dashboard analytics for business insights and reporting

## External Dependencies

### Core Dependencies
- **Flask**: Web framework with SQLAlchemy integration
- **Database**: SQLite for development, PostgreSQL support for production
- **Security**: Werkzeug for password hashing and security utilities
- **Rate Limiting**: Flask-Limiter with memory storage backend

### Frontend Libraries
- **Bootstrap 5**: CSS framework for responsive design
- **Font Awesome**: Icon library for UI elements
- **Google Fonts (Poppins)**: Typography system
- **AOS Library**: Animation framework for scroll effects
- **SweetAlert2**: Enhanced alert and modal system

### Payment Integration
- **UPI Payment**: QR code generation for Indian payment systems
- **QR Code Library**: Python qrcode with PIL for image generation

### Development Tools
- **Logging**: Python logging with configurable levels
- **Environment Variables**: Configuration through environment variables
- **Proxy Support**: ProxyFix middleware for deployment behind reverse proxies

### Optional Integrations
- **SMS/Email**: Notification system for order updates
- **Maps API**: Location services for delivery tracking
- **Analytics**: Business intelligence and reporting tools