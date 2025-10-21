# VPS Management Platform

A comprehensive VPS (Virtual Private Server) management platform with user authentication, dashboard, VPS instance management, automated payment processing, and plan purchasing functionality.

## 🚀 Features

- **User Authentication**: Secure registration, login, and session management
- **User Dashboard**: Comprehensive dashboard for VPS instance management
- **VPS Instance Management**: Create, start, stop, restart, and delete VPS instances
- **Automated Payment Flow**: Seamless payment processing for VPS instance creation
- **Plan Selection**: Multiple VPS plans with different specifications
- **Payment Methods**: Support for credit card, PayPal, and cryptocurrency payments
- **Real-time Monitoring**: Resource usage tracking and instance status monitoring
- **Responsive Design**: Works on all devices from desktop to mobile
- **AI Chatbot**: Integrated support assistant for VPS-related queries

## 🏗️ Project Architecture

```
VPS/
├── app/                    # Backend API with FastAPI
│   ├── __init__.py         # App initialization
│   ├── auth.py             # Authentication logic
│   ├── chat_service.py     # AI chatbot service
│   ├── crud.py             # Database operations (Create, Read, Update, Delete)
│   ├── database.py         # SQLite database setup
│   ├── database_mongo.py   # MongoDB setup
│   ├── main.py             # API routes and endpoints
│   ├── models.py           # Database models
│   └── schemas.py          # Pydantic schemas
├── frontend/               # Frontend files
│   ├── index.html          # Main landing page with login/signup
│   ├── dashboard.html      # User dashboard after login
│   ├── payment.html        # Payment processing page
│   ├── styles.css          # All styling for the application
│   ├── script.js           # JavaScript for main page functionality
│   ├── dashboard.js        # JavaScript for dashboard functionality
│   ├── payment.js          # JavaScript for payment processing
│   └── chatbot.js          # Chatbot integration
├── mcp_server/             # Model Context Protocol server
│   ├── server.py           # AI integration server
│   └── requirements.txt    # MCP server dependencies
├── start_servers.py        # Script to start both backend servers
├── requirements.txt        # Main project dependencies
├── README.md               # This file
└── vps_management.db       # SQLite database file
```

## 🛠️ Requirements

- Python 3.8 or higher
- pip package manager
- Node.js (optional, for frontend development)

## 📦 Installation & Setup

### Method 1: Complete Setup with Backend (Recommended)

1. **Clone the repository** (if applicable) or navigate to the project directory:
   ```bash
   cd C:\Users\Chakradhar\Desktop\VPS_\VPS
   ```

2. **Create a virtual environment** (recommended):
   ```bash
   python -m venv .venv
   .venv\Scripts\activate  # On Windows
   # source .venv/bin/activate  # On Linux/Mac
   ```

3. **Install required Python packages**:
   ```bash
   pip install -r requirements.txt
   ```
   
   If requirements.txt doesn't exist, install the following:
   ```bash
   pip install fastapi uvicorn python-jose[cryptography] passlib[bcrypt] sqlalchemy psycopg2-binary python-multipart motor ollama
   ```

4. **Start both backend servers**:
   ```bash
   python start_servers.py
   ```
   
   This will start:
   - Main backend API server on `http://127.0.0.1:8000`
   - MCP (Model Context Protocol) server on `http://127.0.0.1:8001`

5. **In a new terminal, start the frontend server**:

   To start frontend: go to the frontend and double click on index.html

   ```bash
   cd C:\Users\Chakradhar\Desktop\VPS_\VPS
   python -m http.server 8002
   ```
   
   Note: Using port 8002 to avoid conflicts with the API server on 8000

6. **Access the application**:
   - Frontend: `http://localhost:8002`
   - API Documentation: `http://127.0.0.1:8000/docs`
   - MCP Server: `http://127.0.0.1:8001`

### Method 2: Development Setup (Frontend Only)

1. **Start only the frontend server**:
   ```bash
   python -m http.server 8080
   ```

2. **Access the application** at: `http://localhost:8080`
   
   *Note: This will only work if you have the backend server running separately*

## ✅ API Endpoints

### Authentication Endpoints
- `POST /token` - User login and JWT token generation
- `POST /signup` - User registration
- `GET /me` - Get current user information

### Client Management Endpoints
- `POST /clients` - Create a new client
- `GET /clients` - Get all clients (with optional filtering)
- `GET /clients/{client_id}` - Get specific client
- `PUT /clients/{client_id}` - Update client information
- `DELETE /clients/{client_id}` - Delete client

### Invoice Management Endpoints
- `POST /invoices` - Create a new invoice
- `GET /invoices` - Get all invoices (with optional filtering)
- `GET /invoices/{invoice_id}` - Get specific invoice
- `PUT /invoices/{invoice_id}` - Update invoice
- `DELETE /invoices/{invoice_id}` - Delete invoice

### VPS Instance Management Endpoints
- `POST /vps/instances/` - Create new VPS instance
- `GET /vps/instances` - Get user's VPS instances
- `POST /vps/instances/{instance_id}/{action}` - Manage VPS instance (start/stop/restart)
- `DELETE /vps/instances/{instance_id}` - Delete VPS instance

### VPS Plan Management Endpoints
- `POST /vps/plans/purchase` - Purchase VPS plan

### Chat & AI Integration Endpoints
- `POST /chat` - Chat with VPS support assistant
- `POST /query` - Query VPS knowledge base
- `GET /chat/session/{session_id}` - Get chat session

### Utility Endpoints
- `GET /health` - Health check endpoint

## 🎯 Usage Guide

### User Registration & Login
1. Open the application in your browser
2. Click on "Sign Up" to create a new account
3. Fill in your username, email, and password
4. Click "Login" to access your dashboard

### Creating a VPS Instance
1. Navigate to the dashboard
2. Click "Create Instance" button
3. Fill in the instance details:
   - Instance Name (e.g., "my-web-server")
   - Region selection (US East, US West, EU West, AP South)
   - Plan selection (Basic, Professional, Enterprise)
   - Operating System (Ubuntu, CentOS, Debian)
   - Optional SSH key
4. Click "Create Instance" - you'll be redirected to the payment page
5. Complete the payment process to finalize your VPS instance creation

### Managing VPS Instances
- **Start**: Start a stopped VPS instance
- **Stop**: Stop a running VPS instance
- **Restart**: Restart a VPS instance
- **Delete**: Remove a VPS instance permanently

### Purchasing Plans
1. Go to the "Plans" tab in the dashboard
2. Select your desired plan (Basic, Professional, or Enterprise)
3. Click "Buy Now" to proceed to payment
4. Complete the payment process

### Using the AI Chatbot
1. Click the chatbot button (speech bubble icon) in the bottom right
2. Type your question about VPS management or account
3. The AI assistant will provide helpful responses

## 💳 Payment Flow

The application implements a secure payment flow:
1. User creates VPS instance configuration
2. User redirected to payment page with order summary
3. User selects payment method (Credit Card, PayPal, or Cryptocurrency)
4. Payment processed securely
5. VPS instance created after successful payment
6. User redirected back to dashboard

## 🔐 Security Features

- JWT (JSON Web Token) authentication
- Password hashing with bcrypt
- CORS (Cross-Origin Resource Sharing) protection
- Input validation and sanitization
- Secure payment processing
- Role-based access control

## 📊 Database Schema

The application uses a hybrid database approach:
- **SQLite**: For structured data (users, clients, invoices, VPS plans, technical specs)
- **MongoDB**: For unstructured data (chat logs, user sessions, analytics)

### Key Models
- **User**: Authentication and account management
- **Client**: VPS client information
- **Invoice**: Billing and payment records
- **VPSPlan**: Available VPS plans and specifications
- **TechnicalSpec**: Hardware and software specifications
- **FAQ**: Frequently Asked Questions
- **TroubleshootingGuide**: Solution guides for common issues

## 🤖 AI Integration

The platform includes an intelligent chatbot that:
- Answers VPS-related questions
- Provides troubleshooting guidance
- Retrieves relevant FAQ information
- Offers plan recommendations
- Accesses database for user-specific information

## 🧪 Testing

To test the application functionality:
1. Register a new user account
2. Login with your credentials
3. Navigate the dashboard
4. Create a VPS instance (goes through payment flow)
5. Manage your VPS instances (start/stop/restart/delete)
6. Purchase a subscription plan
7. Interact with the AI chatbot for support

## 🔧 Troubleshooting

### Common Issues
- **Server won't start**: Ensure all required packages are installed
- **Database connection errors**: Check if SQLite and MongoDB are accessible
- **Payment processing fails**: Verify payment details and backend API is running
- **Chatbot not responding**: Ensure the MCP server is running on port 8001

### API Documentation
Full API documentation is available at: `http://127.0.0.1:8000/docs`

## 📞 Support

For technical support or questions:
- Check the FAQ section in the dashboard
- Use the integrated chatbot for immediate assistance
- Contact the development team through the support form

