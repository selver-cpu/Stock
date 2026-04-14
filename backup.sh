#!/bin/bash

# Stock Manager Backup Script
# Author: Cascade AI
# Version: 1.0

set -e

# Configuration
APP_DIR="/opt/stock-manager"
BACKUP_DIR="/opt/stock-manager/backups"
DATE=$(date +%Y%m%d_%H%M%S)
RETENTION_DAYS=30
LOG_FILE="/opt/stock-manager/logs/backup.log"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging function
log() {
    echo "$(date '+%Y-%m-%d %H:%M:%S') - $1" | tee -a "$LOG_FILE"
}

# Print functions
print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
    log "INFO: $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
    log "SUCCESS: $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
    log "WARNING: $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
    log "ERROR: $1"
}

# Check if running as correct user
check_user() {
    if [[ "$(whoami)" != "stockuser" && "$EUID" -eq 0 ]]; then
        print_status "Running as root, switching to stockuser..."
        exec sudo -u stockuser "$0" "$@"
    fi
}

# Create backup directory
create_backup_dir() {
    if [[ ! -d "$BACKUP_DIR" ]]; then
        mkdir -p "$BACKUP_DIR"
        print_status "Created backup directory: $BACKUP_DIR"
    fi
}

# Backup database
backup_database() {
    print_status "Backing up database..."
    
    if [[ -f "$APP_DIR/stock.db" ]]; then
        # Create database backup
        cp "$APP_DIR/stock.db" "$BACKUP_DIR/stock_$DATE.db"
        
        # Verify backup
        if [[ -f "$BACKUP_DIR/stock_$DATE.db" ]]; then
            local size=$(du -h "$BACKUP_DIR/stock_$DATE.db" | cut -f1)
            print_success "Database backed up: stock_$DATE.db ($size)"
        else
            print_error "Database backup failed"
            return 1
        fi
    else
        print_warning "Database file not found: $APP_DIR/stock.db"
    fi
}

# Backup application files
backup_app_files() {
    print_status "Backing up application files..."
    
    # Create application backup (excluding certain directories)
    tar -czf "$BACKUP_DIR/app_$DATE.tar.gz" \
        -C "$APP_DIR" \
        --exclude='venv' \
        --exclude='backups' \
        --exclude='logs' \
        --exclude='*.log' \
        --exclude='*.pyc' \
        --exclude='__pycache__' \
        --exclude='.git' \
        .
    
    # Verify backup
    if [[ -f "$BACKUP_DIR/app_$DATE.tar.gz" ]]; then
        local size=$(du -h "$BACKUP_DIR/app_$DATE.tar.gz" | cut -f1)
        print_success "Application files backed up: app_$DATE.tar.gz ($size)"
    else
        print_error "Application backup failed"
        return 1
    fi
}

# Backup configuration
backup_config() {
    print_status "Backing up configuration..."
    
    # Create configuration backup
    tar -czf "$BACKUP_DIR/config_$DATE.tar.gz" \
        -C "$APP_DIR" \
        .env \
        nginx.conf \
        stock-manager.service \
        docker-compose.yml \
        Dockerfile \
        2>/dev/null || true
    
    if [[ -f "$BACKUP_DIR/config_$DATE.tar.gz" ]]; then
        local size=$(du -h "$BACKUP_DIR/config_$DATE.tar.gz" | cut -f1)
        print_success "Configuration backed up: config_$DATE.tar.gz ($size)"
    else
        print_warning "Configuration backup failed or no config files found"
    fi
}

# Cleanup old backups
cleanup_old_backups() {
    print_status "Cleaning up old backups (older than $RETENTION_DAYS days)..."
    
    local deleted_count=0
    
    # Clean up database backups
    while IFS= read -r -d '' file; do
        rm "$file"
        ((deleted_count++))
    done < <(find "$BACKUP_DIR" -name "stock_*.db" -mtime +$RETENTION_DAYS -print0 2>/dev/null)
    
    # Clean up application backups
    while IFS= read -r -d '' file; do
        rm "$file"
        ((deleted_count++))
    done < <(find "$BACKUP_DIR" -name "app_*.tar.gz" -mtime +$RETENTION_DAYS -print0 2>/dev/null)
    
    # Clean up configuration backups
    while IFS= read -r -d '' file; do
        rm "$file"
        ((deleted_count++))
    done < <(find "$BACKUP_DIR" -name "config_*.tar.gz" -mtime +$RETENTION_DAYS -print0 2>/dev/null)
    
    if [[ $deleted_count -gt 0 ]]; then
        print_success "Cleaned up $deleted_count old backup files"
    else
        print_status "No old backups to clean up"
    fi
}

# Verify backup integrity
verify_backups() {
    print_status "Verifying backup integrity..."
    
    local errors=0
    
    # Verify database backup
    if [[ -f "$BACKUP_DIR/stock_$DATE.db" ]]; then
        if sqlite3 "$BACKUP_DIR/stock_$DATE.db" "SELECT COUNT(*) FROM materials;" >/dev/null 2>&1; then
            print_success "Database backup integrity verified"
        else
            print_error "Database backup integrity check failed"
            ((errors++))
        fi
    fi
    
    # Verify application backup
    if [[ -f "$BACKUP_DIR/app_$DATE.tar.gz" ]]; then
        if tar -tzf "$BACKUP_DIR/app_$DATE.tar.gz" >/dev/null 2>&1; then
            print_success "Application backup integrity verified"
        else
            print_error "Application backup integrity check failed"
            ((errors++))
        fi
    fi
    
    return $errors
}

# Generate backup report
generate_report() {
    print_status "Generating backup report..."
    
    local report_file="$BACKUP_DIR/backup_report_$DATE.txt"
    
    cat > "$report_file" << EOF
Stock Manager Backup Report
==========================
Date: $(date)
Hostname: $(hostname)
User: $(whoami)

Backup Summary:
- Database: stock_$DATE.db
- Application: app_$DATE.tar.gz
- Configuration: config_$DATE.tar.gz

Backup Statistics:
- Total backups: $(find "$BACKUP_DIR" -name "*.db" -o -name "*.tar.gz" | wc -l)
- Database backups: $(find "$BACKUP_DIR" -name "stock_*.db" | wc -l)
- Application backups: $(find "$BACKUP_DIR" -name "app_*.tar.gz" | wc -l)
- Configuration backups: $(find "$BACKUP_DIR" -name "config_*.tar.gz" | wc -l)

Disk Usage:
- Backup directory: $(du -sh "$BACKUP_DIR" 2>/dev/null | cut -f1 || echo "N/A")
- Database: $(du -h "$BACKUP_DIR/stock_$DATE.db" 2>/dev/null | cut -f1 || echo "N/A")
- Application: $(du -h "$BACKUP_DIR/app_$DATE.tar.gz" 2>/dev/null | cut -f1 || echo "N/A")

System Information:
- OS: $(uname -s -r)
- Python: $(python3 --version 2>/dev/null || echo "N/A")
- Disk space: $(df -h "$BACKUP_DIR" | tail -1 | awk '{print $4}')

EOF
    
    print_success "Backup report generated: backup_report_$DATE.txt"
}

# Send notification (optional)
send_notification() {
    # This function can be customized to send email, Slack, or other notifications
    # For now, it just logs the completion
    print_success "Backup process completed successfully"
}

# Main backup function
main() {
    print_status "Starting Stock Manager backup process..."
    
    # Check user
    check_user
    
    # Create backup directory
    create_backup_dir
    
    # Perform backups
    backup_database
    backup_app_files
    backup_config
    
    # Verify integrity
    if verify_backups; then
        print_success "All backup integrity checks passed"
    else
        print_warning "Some backup integrity checks failed"
    fi
    
    # Cleanup old backups
    cleanup_old_backups
    
    # Generate report
    generate_report
    
    # Send notification
    send_notification
    
    print_success "Backup process completed successfully!"
}

# Handle command line arguments
case "${1:-full}" in
    "database")
        check_user
        create_backup_dir
        backup_database
        ;;
    "app")
        check_user
        create_backup_dir
        backup_app_files
        ;;
    "config")
        check_user
        create_backup_dir
        backup_config
        ;;
    "cleanup")
        check_user
        cleanup_old_backups
        ;;
    "verify")
        verify_backups
        ;;
    "full"|*)
        main
        ;;
esac
