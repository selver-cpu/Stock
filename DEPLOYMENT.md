# Stock Manager Deployment Guide

## Overview
This guide provides comprehensive instructions for deploying the Stock Manager application in production environments with full security, backup, and monitoring capabilities.

## Table of Contents
1. [Prerequisites](#prerequisites)
2. [Deployment Options](#deployment-options)
3. [Option 1: Automated Deployment Script](#option-1-automated-deployment-script)
4. [Option 2: Docker Deployment](#option-2-docker-deployment)
5. [Option 3: Manual Deployment](#option-3-manual-deployment)
6. [Post-Deployment Configuration](#post-deployment-configuration)
7. [Monitoring and Maintenance](#monitoring-and-maintenance)
8. [Troubleshooting](#troubleshooting)

## Prerequisites

### System Requirements
- **OS**: Ubuntu 20.04+ / Debian 10+ / CentOS 8+
- **RAM**: Minimum 2GB, Recommended 4GB
- **Storage**: Minimum 20GB, Recommended 50GB
- **CPU**: Minimum 2 cores, Recommended 4 cores
- **Network**: Stable internet connection with static IP

### Software Requirements
- Python 3.8+
- Nginx (for reverse proxy)
- SSL certificate (Let's Encrypt recommended)
- Domain name (for HTTPS)

### Security Requirements
- Non-root user with sudo privileges
- Firewall configured
- SSH access with key-based authentication

## Deployment Options

### Option 1: Automated Deployment Script
**Recommended for**: Quick setup with minimal configuration

### Option 2: Docker Deployment
**Recommended for**: Containerized environments, scalability, and isolation

### Option 3: Manual Deployment
**Recommended for**: Custom configurations, specific requirements

---

## Option 1: Automated Deployment Script

### Step 1: Prepare the Server
```bash
# Update the server
sudo apt update && sudo apt upgrade -y

# Create deployment directory
mkdir -p /tmp/stock-deploy
cd /tmp/stock-deploy

# Copy application files
cp -r /path/to/stock-manager/* .
```

### Step 2: Configure Deployment
```bash
# Edit the deploy script
nano deploy.sh

# Update these variables:
DOMAIN="your-domain.com"
SSL_EMAIL="admin@your-domain.com"
```

### Step 3: Run Deployment
```bash
# Make script executable
chmod +x deploy.sh

# Run deployment (requires root)
sudo ./deploy.sh
```

### Step 4: Verify Deployment
```bash
# Check service status
sudo systemctl status stock-manager

# Check application logs
sudo journalctl -u stock-manager -f

# Test application
curl -f https://your-domain.com
```

---

## Option 2: Docker Deployment

### Step 1: Install Docker
```bash
# Install Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh

# Install Docker Compose
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose
```

### Step 2: Configure Environment
```bash
# Create environment file
cat > .env << EOF
SECRET_KEY=$(openssl rand -hex 32)
DEBUG_MODE=False
DB_PATH=/app/data/stock.db
BACKUP_INTERVAL=3600
RATE_LIMIT_REQUESTS=100
RATE_LIMIT_WINDOW=60
EOF
```

### Step 3: Build and Run
```bash
# Build and start containers
docker-compose up -d

# Check container status
docker-compose ps

# View logs
docker-compose logs -f stock-manager
```

### Step 4: Configure SSL
```bash
# Install certbot
sudo apt install certbot

# Generate SSL certificate
sudo certbot certonly --standalone -d your-domain.com

# Copy certificates to nginx
sudo cp /etc/letsencrypt/live/your-domain.com/fullchain.pem ./ssl/
sudo cp /etc/letsencrypt/live/your-domain.com/privkey.pem ./ssl/
```

### Step 5: Restart with SSL
```bash
# Restart nginx with SSL
docker-compose restart nginx
```

---

## Option 3: Manual Deployment

### Step 1: Install Dependencies
```bash
# Install Python and dependencies
sudo apt update
sudo apt install -y python3.12 python3.12-venv python3.12-pip nginx sqlite3

# Install SSL tools
sudo apt install -y certbot python3-certbot-nginx
```

### Step 2: Create Service User
```bash
# Create non-root user
sudo useradd -r -s /bin/false -d /opt/stock-manager stockuser
sudo mkdir -p /opt/stock-manager
sudo chown stockuser:stockuser /opt/stock-manager
```

### Step 3: Setup Application
```bash
# Copy application files
sudo cp -r . /opt/stock-manager/
sudo chown -R stockuser:stockuser /opt/stock-manager

# Create virtual environment
cd /opt/stock-manager
sudo -u stockuser python3.12 -m venv venv
sudo -u stockuser venv/bin/pip install -r requirements.txt
```

### Step 4: Configure Environment
```bash
# Create environment file
sudo -u stockuser tee .env > /dev/null << EOF
SECRET_KEY=$(openssl rand -hex 32)
DEBUG_MODE=False
DB_PATH=/opt/stock-manager/stock.db
BACKUP_INTERVAL=3600
RATE_LIMIT_REQUESTS=100
RATE_LIMIT_WINDOW=60
EOF

# Set permissions
sudo chmod 600 /opt/stock-manager/.env
```

### Step 5: Setup Systemd Service
```bash
# Copy service file
sudo cp stock-manager.service /etc/systemd/system/

# Enable and start service
sudo systemctl daemon-reload
sudo systemctl enable stock-manager
sudo systemctl start stock-manager
```

### Step 6: Configure Nginx
```bash
# Copy nginx configuration
sudo cp nginx.conf /etc/nginx/nginx.conf

# Update domain in nginx.conf
sudo sed -i 's/your-domain.com/your-actual-domain.com/g' /etc/nginx/nginx.conf

# Test and reload nginx
sudo nginx -t
sudo systemctl reload nginx
```

### Step 7: Setup SSL
```bash
# Generate SSL certificate
sudo certbot --nginx -d your-domain.com

# Setup auto-renewal
echo "0 12 * * * /usr/bin/certbot renew --quiet" | sudo crontab -
```

---

## Post-Deployment Configuration

### Security Configuration
```bash
# Change default admin password
# Login to application and change via UI or:
sqlite3 /opt/stock-manager/stock.db "UPDATE users SET password = 'new_hashed_password' WHERE username = 'admin';"

# Configure firewall
sudo ufw allow ssh
sudo ufw allow 'Nginx Full'
sudo ufw enable

# Setup fail2ban (optional)
sudo apt install fail2ban
sudo systemctl enable fail2ban
```

### Backup Configuration
```bash
# Make backup script executable
sudo chmod +x /opt/stock-manager/backup.sh

# Setup daily backup cron
echo "0 2 * * * /opt/stock-manager/backup.sh" | sudo crontab -

# Test backup
sudo -u stockuser /opt/stock-manager/backup.sh
```

### Monitoring Configuration
```bash
# Setup log rotation
sudo cp stock-manager.logrotate /etc/logrotate.d/

# Setup monitoring script (optional)
cat > /opt/stock-manager/monitor.sh << 'EOF'
#!/bin/bash
# Basic health check
if ! curl -f http://localhost:5000/ > /dev/null 2>&1; then
    echo "Stock Manager is down!" | mail -s "Alert: Stock Manager Down" admin@your-domain.com
    sudo systemctl restart stock-manager
fi
EOF

# Add to crontab (every 5 minutes)
echo "*/5 * * * * /opt/stock-manager/monitor.sh" | sudo crontab -
```

---

## Monitoring and Maintenance

### Health Checks
```bash
# Check application status
curl -f https://your-domain.com/health

# Check service status
sudo systemctl status stock-manager

# Check nginx status
sudo systemctl status nginx

# Check disk space
df -h /opt/stock-manager
```

### Log Management
```bash
# View application logs
sudo journalctl -u stock-manager -f

# View nginx logs
sudo tail -f /var/log/nginx/access.log
sudo tail -f /var/log/nginx/error.log

# View backup logs
sudo tail -f /opt/stock-manager/logs/backup.log
```

### Performance Monitoring
```bash
# Check system resources
htop
iostat -x 1
free -h

# Check application performance
curl -w "@curl-format.txt" -o /dev/null -s https://your-domain.com/
```

### Regular Maintenance
```bash
# Weekly maintenance script
cat > /opt/stock-manager/maintenance.sh << 'EOF'
#!/bin/bash
echo "Starting weekly maintenance..."

# Clean old logs
find /opt/stock-manager/logs -name "*.log" -mtime +7 -delete

# Optimize database
sqlite3 /opt/stock-manager/stock.db "VACUUM;"

# Check disk space
df -h /opt/stock-manager

# Check service status
systemctl is-active stock-manager

echo "Weekly maintenance completed"
EOF

# Add to crontab (weekly on Sunday at 3 AM)
echo "0 3 * * 0 /opt/stock-manager/maintenance.sh" | sudo crontab -
```

---

## Troubleshooting

### Common Issues

#### Application Not Starting
```bash
# Check service status
sudo systemctl status stock-manager

# Check logs
sudo journalctl -u stock-manager -n 50

# Check configuration
sudo cat /opt/stock-manager/.env

# Check permissions
sudo ls -la /opt/stock-manager/
```

#### Database Issues
```bash
# Check database integrity
sqlite3 /opt/stock-manager/stock.db "PRAGMA integrity_check;"

# Check database size
du -h /opt/stock-manager/stock.db

# Backup database before repair
cp /opt/stock-manager/stock.db /opt/stock-manager/stock.db.backup

# Repair database if needed
sqlite3 /opt/stock-manager/stock.db "REINDEX;"
```

#### SSL Certificate Issues
```bash
# Check certificate status
sudo certbot certificates

# Renew certificate manually
sudo certbot renew

# Check nginx SSL configuration
sudo nginx -t
```

#### Performance Issues
```bash
# Check system resources
free -h
df -h
top

# Check application logs for errors
sudo journalctl -u stock-manager -f

# Restart services if needed
sudo systemctl restart stock-manager
sudo systemctl restart nginx
```

### Emergency Procedures

#### Restore from Backup
```bash
# Stop application
sudo systemctl stop stock-manager

# Restore database
cp /opt/stock-manager/backups/stock_YYYYMMDD_HHMMSS.db /opt/stock-manager/stock.db

# Restore application files
tar -xzf /opt/stock-manager/backups/app_YYYYMMDD_HHMMSS.tar.gz -C /opt/stock-manager/

# Start application
sudo systemctl start stock-manager
```

#### Emergency Restart
```bash
# Restart all services
sudo systemctl restart stock-manager
sudo systemctl restart nginx

# Check status
sudo systemctl status stock-manager
sudo systemctl status nginx
```

### Support and Documentation
- Application logs: `/opt/stock-manager/logs/`
- Backup location: `/opt/stock-manager/backups/`
- Configuration: `/opt/stock-manager/.env`
- Service file: `/etc/systemd/system/stock-manager.service`

---

## Security Best Practices

1. **Regular Updates**: Keep system and packages updated
2. **Strong Passwords**: Use complex passwords for all accounts
3. **SSL/TLS**: Always use HTTPS in production
4. **Firewall**: Configure firewall properly
5. **Backups**: Regular automated backups
6. **Monitoring**: Monitor system and application health
7. **Access Control**: Limit access to necessary personnel only
8. **Audit Logs**: Regular review of access and error logs

---

## Performance Optimization

1. **Database Optimization**: Regular VACUUM and indexing
2. **Caching**: Enable nginx caching for static files
3. **Load Balancing**: Consider load balancer for high traffic
4. **CDN**: Use CDN for static assets
5. **Compression**: Enable gzip compression
6. **Resource Limits**: Set appropriate resource limits

---

## Scaling Considerations

1. **Horizontal Scaling**: Multiple application instances
2. **Database Scaling**: Consider PostgreSQL for large datasets
3. **File Storage**: Use object storage for large files
4. **Caching Layer**: Redis for session and data caching
5. **Microservices**: Consider splitting into microservices for large scale

---

This deployment guide provides a comprehensive foundation for deploying the Stock Manager application in production environments with security, reliability, and scalability considerations.
