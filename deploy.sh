#!/bin/bash

# Stock Manager Deployment Script
# Author: Cascade AI
# Version: 1.0

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
APP_NAME="stock-manager"
APP_DIR="/opt/$APP_NAME"
SERVICE_USER="stockuser"
PYTHON_VERSION="3.12"
DOMAIN="your-domain.com"  # Change this to your domain
SSL_EMAIL="admin@your-domain.com"  # Change this to your email

# Functions
print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if running as root
check_root() {
    if [[ $EUID -ne 0 ]]; then
        print_error "This script must be run as root"
        exit 1
    fi
}

# Update system
update_system() {
    print_status "Updating system packages..."
    apt update && apt upgrade -y
    print_success "System updated"
}

# Install dependencies
install_dependencies() {
    print_status "Installing dependencies..."
    apt install -y \
        python$PYTHON_VERSION \
        python$PYTHON_VERSION-venv \
        python$PYTHON_VERSION-pip \
        nginx \
        certbot \
        python3-certbot-nginx \
        sqlite3 \
        git \
        curl \
        wget \
        ufw
    
    print_success "Dependencies installed"
}

# Create service user
create_service_user() {
    print_status "Creating service user..."
    if ! id "$SERVICE_USER" &>/dev/null; then
        useradd -r -s /bin/false -d $APP_DIR $SERVICE_USER
        print_success "Service user created"
    else
        print_warning "Service user already exists"
    fi
}

# Create application directory
create_app_directory() {
    print_status "Creating application directory..."
    mkdir -p $APP_DIR
    chown $SERVICE_USER:$SERVICE_USER $APP_DIR
    print_success "Application directory created"
}

# Copy application files
copy_application() {
    print_status "Copying application files..."
    
    # Copy all files from current directory
    cp -r * $APP_DIR/
    
    # Set permissions
    chown -R $SERVICE_USER:$SERVICE_USER $APP_DIR
    chmod +x $APP_DIR/*.py
    chmod +x $APP_DIR/*.sh
    
    print_success "Application files copied"
}

# Setup Python virtual environment
setup_virtual_env() {
    print_status "Setting up Python virtual environment..."
    
    cd $APP_DIR
    sudo -u $SERVICE_USER python$PYTHON_VERSION -m venv venv
    sudo -u $SERVICE_USER venv/bin/pip install --upgrade pip
    sudo -u $SERVICE_USER venv/bin/pip install -r requirements.txt
    
    print_success "Virtual environment setup complete"
}

# Setup environment variables
setup_environment() {
    print_status "Setting up environment variables..."
    
    # Generate secure secret key
    SECRET_KEY=$(openssl rand -hex 32)
    
    # Create .env file
    cat > $APP_DIR/.env << EOF
# Environment Variables for Stock Manager
SECRET_KEY=$SECRET_KEY
DEBUG_MODE=False
DB_PATH=$APP_DIR/stock.db
BACKUP_INTERVAL=3600
PRODUCTION=True
RATE_LIMIT_REQUESTS=100
RATE_LIMIT_WINDOW=60
EOF

    chown $SERVICE_USER:$SERVICE_USER $APP_DIR/.env
    chmod 600 $APP_DIR/.env
    
    print_success "Environment variables configured"
}

# Initialize database
initialize_database() {
    print_status "Initializing database..."
    
    cd $APP_DIR
    sudo -u $SERVICE_USER venv/bin/python -c "
from app import init_db, create_user
init_db()
create_user('admin', 'admin123', 'admin', 'Administrator')
print('Database initialized with admin user')
"
    
    print_success "Database initialized"
}

# Setup systemd service
setup_systemd_service() {
    print_status "Setting up systemd service..."
    
    cat > /etc/systemd/system/$APP_NAME.service << EOF
[Unit]
Description=Stock Manager Web Application
After=network.target

[Service]
Type=simple
User=$SERVICE_USER
Group=$SERVICE_USER
WorkingDirectory=$APP_DIR
Environment=PATH=$APP_DIR/venv/bin
EnvironmentFile=$APP_DIR/.env
ExecStart=$APP_DIR/venv/bin/python app.py --no-ssl
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

    systemctl daemon-reload
    systemctl enable $APP_NAME
    systemctl start $APP_NAME
    
    print_success "Systemd service configured and started"
}

# Setup nginx
setup_nginx() {
    print_status "Setting up nginx..."
    
    cat > /etc/nginx/sites-available/$APP_NAME << EOF
server {
    listen 80;
    server_name $DOMAIN;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_connect_timeout 60s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;
    }

    location /static {
        alias $APP_DIR/static;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }
}
EOF

    ln -sf /etc/nginx/sites-available/$APP_NAME /etc/nginx/sites-enabled/
    rm -f /etc/nginx/sites-enabled/default
    
    nginx -t && systemctl reload nginx
    print_success "Nginx configured"
}

# Setup SSL with Let's Encrypt
setup_ssl() {
    print_status "Setting up SSL certificate..."
    
    # Get SSL certificate
    certbot --nginx -d $DOMAIN --email $SSL_EMAIL --agree-tos --non-interactive
    
    # Setup auto-renewal
    echo "0 12 * * * /usr/bin/certbot renew --quiet" | crontab -
    
    print_success "SSL certificate installed and auto-renewal configured"
}

# Setup firewall
setup_firewall() {
    print_status "Setting up firewall..."
    
    ufw --force reset
    ufw default deny incoming
    ufw default allow outgoing
    ufw allow ssh
    ufw allow 'Nginx Full'
    ufw --force enable
    
    print_success "Firewall configured"
}

# Setup backup script
setup_backup() {
    print_status "Setting up backup script..."
    
    cat > $APP_DIR/backup.sh << 'EOF'
#!/bin/bash
BACKUP_DIR="/opt/stock-manager/backups"
APP_DIR="/opt/stock-manager"
DATE=$(date +%Y%m%d_%H%M%S)

# Create backup directory
mkdir -p $BACKUP_DIR

# Backup database
cp $APP_DIR/stock.db $BACKUP_DIR/stock_$DATE.db

# Backup application files
tar -czf $BACKUP_DIR/app_$DATE.tar.gz -C $APP_DIR --exclude='venv' --exclude='backups' --exclude='*.log' .

# Keep only last 7 days of backups
find $BACKUP_DIR -name "*.db" -mtime +7 -delete
find $BACKUP_DIR -name "*.tar.gz" -mtime +7 -delete

echo "Backup completed: $DATE"
EOF

    chmod +x $APP_DIR/backup.sh
    chown $SERVICE_USER:$SERVICE_USER $APP_DIR/backup.sh
    
    # Add to crontab (daily at 2 AM)
    echo "0 2 * * * $APP_DIR/backup.sh" | crontab -
    
    print_success "Backup script configured"
}

# Setup log rotation
setup_log_rotation() {
    print_status "Setting up log rotation..."
    
    cat > /etc/logrotate.d/$APP_NAME << EOF
$APP_DIR/*.log {
    daily
    missingok
    rotate 30
    compress
    delaycompress
    notifempty
    create 644 $SERVICE_USER $SERVICE_USER
    postrotate
        systemctl reload $APP_NAME
    endscript
}
EOF

    print_success "Log rotation configured"
}

# Final checks and information
final_checks() {
    print_status "Performing final checks..."
    
    # Check service status
    if systemctl is-active --quiet $APP_NAME; then
        print_success "Stock Manager service is running"
    else
        print_error "Stock Manager service is not running"
        systemctl status $APP_NAME
        exit 1
    fi
    
    # Check nginx
    if nginx -t >/dev/null 2>&1; then
        print_success "Nginx configuration is valid"
    else
        print_error "Nginx configuration has errors"
        nginx -t
        exit 1
    fi
    
    # Check database
    if [ -f "$APP_DIR/stock.db" ]; then
        print_success "Database exists"
    else
        print_error "Database not found"
        exit 1
    fi
    
    print_success "All checks passed!"
}

# Display deployment information
display_info() {
    echo ""
    echo -e "${GREEN}===============================================${NC}"
    echo -e "${GREEN}       STOCK MANAGER DEPLOYMENT COMPLETE       ${NC}"
    echo -e "${GREEN}===============================================${NC}"
    echo ""
    echo -e "${BLUE}Application Information:${NC}"
    echo -e "  URL: https://$DOMAIN"
    echo -e "  Admin Username: admin"
    echo -e "  Admin Password: admin123"
    echo -e "  App Directory: $APP_DIR"
    echo -e "  Service User: $SERVICE_USER"
    echo ""
    echo -e "${BLUE}Service Commands:${NC}"
    echo -e "  Start:   sudo systemctl start $APP_NAME"
    echo -e "  Stop:    sudo systemctl stop $APP_NAME"
    echo -e "  Restart: sudo systemctl restart $APP_NAME"
    echo -e "  Status:  sudo systemctl status $APP_NAME"
    echo -e "  Logs:    sudo journalctl -u $APP_NAME -f"
    echo ""
    echo -e "${BLUE}Important Files:${NC}"
    echo -e "  Config:     $APP_DIR/.env"
    echo -e "  Database:   $APP_DIR/stock.db"
    echo -e "  Logs:       $APP_DIR/stock_manager.log"
    echo -e "  Backup:     $APP_DIR/backup.sh"
    echo ""
    echo -e "${YELLOW}IMPORTANT:${NC}"
    echo -e "  1. Change the admin password after first login"
    echo -e "  2. Update the domain and email in this script before deployment"
    echo -e "  3. Configure your DNS to point to this server"
    echo -e "  4. Backup your data regularly"
    echo ""
    echo -e "${GREEN}Deployment completed successfully!${NC}"
    echo ""
}

# Main deployment function
main() {
    print_status "Starting Stock Manager deployment..."
    
    # Check prerequisites
    check_root
    
    # Update DOMAIN and SSL_EMAIL if not changed
    if [[ "$DOMAIN" == "your-domain.com" ]]; then
        print_error "Please update DOMAIN and SSL_EMAIL in the script before running"
        exit 1
    fi
    
    # Run deployment steps
    update_system
    install_dependencies
    create_service_user
    create_app_directory
    copy_application
    setup_virtual_env
    setup_environment
    initialize_database
    setup_systemd_service
    setup_nginx
    setup_ssl
    setup_firewall
    setup_backup
    setup_log_rotation
    final_checks
    display_info
    
    print_success "Stock Manager deployment completed successfully!"
}

# Run main function
main "$@"
