# HR Assistant API

Production-grade AI HR Assistant built with Python, FastAPI, and Google Gemini AI.

## 🚀 Features

- **AI-Powered HR Support**: Intelligent conversation handling with Google Gemini
- **Tool System**: Dynamic tool registry for employee lookup, leave management, policy queries
- **Async Architecture**: Fully async/await for high performance
- **Observability**: OpenTelemetry tracing, metrics, and logging
- **Security**: Input validation, rate limiting, prompt injection protection
- **Production Ready**: Docker deployment with monitoring stack
- **Database**: MySQL with async SQLAlchemy ORM
- **Caching**: Redis for session management and performance

## 📋 Prerequisites

- Docker & Docker Compose
- Python 3.11+ (for local development)
- Google Gemini API Key
- MySQL 8.0+ (if running locally)
- Redis 7+ (if running locally)

## 🛠️ Quick Start

### Using Docker (Recommended)

1. **Clone the repository**
```bash
git clone <repository-url>
cd HR-Chatbot-Application
```

2. **Set up environment**
```bash
make setup-env
```

3. **Configure your API keys**
Edit `.env` file and add your Google Gemini API key:
```env
GEMINI_API_KEY=your-gemini-api-key-here
```

4. **Start the application**
```bash
# Development
make dev

# Production
make prod
```

5. **Access the application**
- API: http://localhost:8000
- API Documentation: http://localhost:8000/docs
- Grafana: http://localhost:3000 (admin/admin123)
- VictoriaMetrics: http://localhost:8428

### Local Development

1. **Install dependencies**
```bash
make install
```

2. **Set up environment variables**
```bash
cp .env.example .env
# Edit .env with your configuration
```

3. **Run database and Redis**
```bash
docker-compose up mysql redis -d
```

4. **Run the application**
```bash
make run-dev
```

## 📁 Project Structure

```
HR-Chatbot-Application/
├── app/
│   ├── configs/           # Configuration settings
│   ├── controllers/       # FastAPI route handlers
│   ├── services/          # Business logic services
│   ├── models/            # Database models
│   ├── tools/             # AI tools for HR tasks
│   ├── schemas/           # Pydantic models
│   ├── observability/     # Tracing and metrics
│   ├── security/          # Security utilities
│   ├── exceptions/        # Custom exceptions
│   └── main.py           # FastAPI application
├── config/               # Configuration files
├── scripts/              # Utility scripts
├── tests/                # Test suite
├── logs/                 # Application logs
├── docker-compose.yml     # Production deployment
├── docker-compose.dev.yml # Development deployment
├── Dockerfile            # Container definition
├── requirements.txt      # Python dependencies
├── Makefile             # Development commands
└── README.md            # This file
```

## 🔧 Configuration

### Environment Variables

Key environment variables:

| Variable | Description | Default |
|----------|-------------|---------|
| `GEMINI_API_KEY` | Google Gemini API key | Required |
| `DATABASE_HOST` | MySQL host | localhost |
| `DATABASE_PORT` | MySQL port | 3307 |
| `REDIS_HOST` | Redis host | localhost |
| `API_KEY` | Optional API key for authentication | None |
| `DEBUG` | Enable debug mode | false |
| `LOG_LEVEL` | Logging level | INFO |

### Database Setup

The application uses MySQL with the following tables:
- `employees` - Employee information
- `leave_balances` - Leave balance tracking
- `leave_requests` - Leave request records
- `hr_policies` - HR policies and procedures

## 🤖 AI Assistant Capabilities

The HR Assistant can handle:

### Employee Information
- **Lookup employees** by ID, email, or name
- **Get employee details** including department, position, contact info
- **Search employees** with filters

### Leave Management
- **Check leave balance** for any leave type
- **Apply for leave** with automatic validation
- **Get leave history** and status
- **Leave types**: Annual, Sick, Personal, Maternity

### HR Policies
- **Search HR policies** by keyword or category
- **Get policy details** and procedures
- **Categories**: Leave, Benefits, Payroll, Attendance

### General HR Support
- **Answer HR questions** with AI-powered responses
- **Provide guidance** on HR procedures
- **Escalate complex issues** to human HR

## 📊 API Endpoints

### Chat Endpoints

#### POST /chat/
Process a chat message with the AI assistant.

**Request:**
```json
{
  "user_id": "EMP123",
  "message": "What is my leave balance?",
  "session_id": "optional-session-id"
}
```

**Response:**
```json
{
  "session_id": "session-uuid",
  "user_id": "EMP123",
  "message": "What is my leave balance?",
  "response": "You currently have 15 days of annual leave remaining.",
  "tool_calls": [
    {
      "name": "leave_balance",
      "parameters": {"employee_id": "EMP123"}
    }
  ],
  "tool_results": [...],
  "processing_time": 1.234,
  "timestamp": "2024-01-01T12:00:00Z"
}
```

#### GET /chat/health
Health check for all services.

#### GET /chat/sessions/{user_id}
Get active sessions for a user.

#### GET /chat/sessions/{user_id}/{session_id}/history
Get conversation history for a session.

### Tool Endpoints

#### GET /chat/tools
Get information about available tools.

#### GET /chat/metrics
Get performance metrics.

## 🔒 Security Features

- **Input Validation**: Comprehensive validation using Pydantic
- **Prompt Injection Protection**: Detects and blocks injection attempts
- **Rate Limiting**: Configurable rate limits per user/IP
- **API Key Authentication**: Optional API key protection
- **Data Sanitization**: Removes malicious content from inputs
- **Sensitive Data Masking**: Masks PII in logs
- **SQL Injection Protection**: SQLAlchemy ORM protection

## 📈 Observability

### Tracing
- **OpenTelemetry** distributed tracing
- **Automatic instrumentation** for FastAPI, SQLAlchemy, Redis
- **Custom spans** for business logic
- **Trace context** propagation

### Metrics
- **Request metrics**: Count, duration, size
- **Business metrics**: Chat requests, tool executions
- **Database metrics**: Query count, duration
- **Error metrics**: Error rates and types
- **System metrics**: Active sessions, connections

### Logging
- **Structured logging** with correlation IDs
- **Log levels**: DEBUG, INFO, WARNING, ERROR
- **Log aggregation**: Centralized logging
- **Security events**: Audit logging

## 🧪 Testing

### Run Tests
```bash
# Run all tests
make test

# Run with coverage
make test-cov

# Run specific test file
pytest tests/test_chat.py -v
```

### Test Coverage
- Unit tests for services and tools
- Integration tests for API endpoints
- Database tests with fixtures
- Security tests for validation

## 🚀 Deployment

### Development Deployment
```bash
make dev
```

### Production Deployment
```bash
make prod
```

### Monitoring Stack
- **VictoriaMetrics**: Metrics storage and querying
- **Grafana**: Visualization and dashboards
- **OpenTelemetry Collector**: Telemetry collection
- **Nginx**: Reverse proxy and SSL termination

### Environment Configuration
- **Development**: Hot reload, debug logs, single worker
- **Production**: Multiple workers, optimized settings, monitoring

## 🛠️ Development Commands

```bash
# Install dependencies
make install

# Run development server
make run-dev

# Format code
make format

# Run linting
make lint

# Clean up
make clean

# Database operations
make db-init
make db-migrate
make db-revision MSG="Add new table"

# Docker operations
make build
make up
make down
make logs

# Shell access
make shell
make db-shell
make redis-shell
```

## 📝 Examples

### Example Chat Interactions

#### Check Leave Balance
```json
{
  "user_id": "EMP123",
  "message": "How many annual leave days do I have left?"
}
```

#### Apply for Leave
```json
{
  "user_id": "EMP123",
  "message": "I want to apply for annual leave from March 15 to March 17, 2024"
}
```

#### Employee Lookup
```json
{
  "user_id": "EMP123",
  "message": "Find John Doe's contact information"
}
```

#### Policy Query
```json
{
  "user_id": "EMP123",
  "message": "What is the company policy on sick leave?"
}
```

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests for new functionality
5. Run the test suite
6. Submit a pull request

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🆘 Support

For issues and questions:
- Create an issue in the repository
- Check the API documentation at `/docs`
- Review the logs in the `logs/` directory

## 🔮 Roadmap

- [ ] Multi-language support
- [ ] Advanced analytics dashboard
- [ ] Integration with HR systems (Workday, SAP)
- [ ] Mobile app support
- [ ] Voice interaction capabilities
- [ ] Advanced AI reasoning chains
- [ ] Custom tool development framework
