# EduFlow Security Enhancements - Quick Start Guide

## 🚀 Getting Started

This guide will help you quickly enable and configure the new security features in EduFlow.

---

## 1️⃣ Initial Setup (5 minutes)

### Step 1: Update Environment Variables

```bash
# Copy the updated environment template
cp .env.example .env
```

### Step 2: Generate Required Keys

Run these commands to generate secure random keys:

```bash
# Generate PII Encryption Key (32 bytes = 64 hex chars)
python -c "import secrets; print(secrets.token_hex(32))"

# Generate Argon2 Salt (32 bytes)
python -c "import secrets; print(secrets.token_hex(32))"

# Generate JWT Secret (if not already set)
python -c "import secrets; print(secrets.token_hex(32))"
```

### Step 3: Update .env File

Edit your `.env` file with the generated keys:

```bash
# Security Keys (REQUIRED - replace with your generated values)
JWT_SECRET=<your_generated_jwt_secret>
ARGON2_SECRET_SALT=<your_generated_argon2_salt>
PII_ENCRYPTION_KEY=<your_generated_encryption_key>

# Enable 2FA for admins (RECOMMENDED for production)
TWO_FACTOR_ISSUER_NAME=EduFlow
TWO_FACTOR_ENFORCED_FOR_ADMINS=true

# Account Lockout (Security best practice)
ACCOUNT_LOCKOUT_THRESHOLD=5
ACCOUNT_LOCKOUT_DURATION_MINUTES=15

# Password Policy (NIST compliant)
PASSWORD_MIN_LENGTH=12
PASSWORD_ADMIN_MIN_LENGTH=16
PASSWORD_HISTORY_COUNT=12
```

---

## 2️⃣ Database Migration (2 minutes)

### Run PII Encryption Migration

```bash
# Navigate to project directory
cd "c:\Users\Milano\Desktop\EduFlow oficc"

# Run the migration script
python scripts/migrate_pii_encryption.py
```

**Expected Output:**
```
================================================================================
PII Data Encryption Migration
================================================================================
✅ PII Encryption Service initialized successfully
✅ Database connection established

Step 1: Adding encrypted columns...
✅ Added column teachers.email_encrypted
✅ Added column teachers.phone_encrypted
✅ Added column students.parent_contact_encrypted

Step 2: Migrating teacher email addresses...
✅ Migrated 50 teacher email addresses

Step 3: Migrating teacher phone numbers...
✅ Migrated 30 teacher phone numbers

Step 4: Migrating student parent contacts...
✅ Migrated 200 student parent contacts

✅ PII ENCRYPTION MIGRATION COMPLETED SUCCESSFULLY
```

---

## 3️⃣ Enable Two-Factor Authentication (Optional but Recommended)

### For Development/Testing

2FA is automatically enforced for admin accounts when:
```bash
TWO_FACTOR_ENFORCED_FOR_ADMINS=true
```

### First Admin Login with 2FA

1. **Login with existing admin credentials**
   ```
   POST /api/admin/login
   {
     "username": "admin",
     "password": "your_password"
   }
   ```

2. **If 2FA is required, you'll receive:**
   ```json
   {
     "success": true,
     "2fa_required": true,
     "user_id": 1,
     "username": "admin"
   }
   ```

3. **Setup 2FA (requires authentication token)**
   ```bash
   # Use the token from step 1 to authenticate
   POST /api/auth/2fa/setup
   Authorization: Bearer <your_token>
   
   Response:
   {
     "success": true,
     "qr_code": "base64_encoded_qr_code_image"
   }
   ```

4. **Scan QR Code with Authenticator App**
   - Google Authenticator
   - Microsoft Authenticator
   - Authy

5. **Enable 2FA with verification code**
   ```bash
   POST /api/auth/2fa/enable
   Authorization: Bearer <your_token>
   {
     "token": "123456"  # 6-digit code from authenticator app
   }
   
   Response:
   {
     "success": true,
     "backup_codes": [
       "a1b2c3d4-e5f6g7h8",
       "i9j0k1l2-m3n4o5p6",
       ... (8 more codes)
     ]
   }
   ```

6. **⚠️ IMPORTANT: Store Backup Codes Securely**
   - Download or screenshot the backup codes
   - Store in a safe place (password manager recommended)
   - Each code can only be used once

---

## 4️⃣ Configure SSO (Optional)

### Google Workspace SSO

1. **Create OAuth2 Credentials in Google Cloud Console:**
   - Go to [Google Cloud Console](https://console.cloud.google.com/)
   - Create new project or select existing
   - Enable Google+ API
   - Create OAuth2 Client ID (Web application)
   - Add authorized redirect URI: `https://your-domain.com/api/auth/oauth/callback`

2. **Update .env file:**
   ```bash
   ENABLE_SSO=true
   OAUTH2_GOOGLE_CLIENT_ID=your_google_client_id
   OAUTH2_GOOGLE_CLIENT_SECRET=your_google_client_secret
   OAUTH2_GOOGLE_REDIRECT_URI=/api/auth/oauth/callback
   OAUTH2_GOOGLE_HOSTED_DOMAIN=yourschool.edu  # Optional: restrict to domain
   ```

### Microsoft Azure AD SSO

1. **Register Application in Azure Portal:**
   - Go to [Azure Portal](https://portal.azure.com/)
   - Azure Active Directory → App registrations → New registration
   - Set redirect URI: `https://your-domain.com/api/auth/oauth/callback`
   - Copy Application (client) ID

2. **Create Client Secret:**
   - Certificates & secrets → New client secret
   - Copy the secret value (not shown again)

3. **Update .env file:**
   ```bash
   OAUTH2_MICROSOFT_CLIENT_ID=your_azure_client_id
   OAUTH2_MICROSOFT_CLIENT_SECRET=your_azure_client_secret
   OAUTH2_MICROSOFT_REDIRECT_URI=/api/auth/oauth/callback
   OAUTH2_MICROSOFT_TENANT=organizations  # or your specific tenant ID
   ```

---

## 5️⃣ Testing the Security Features

### Test Password Policy

```javascript
// In browser console or test page
const validator = new PasswordStrengthMeter();

// Test weak password
console.log(validator.calculateStrength('password123'));
// Output: { score: 20, level: 'Weak', feedback: [...] }

// Test strong password
console.log(validator.calculateStrength('MyStr0ng!P@ssw0rd'));
// Output: { score: 85, level: 'Very Strong', feedback: [] }
```

### Test Account Lockout

```bash
# Attempt multiple failed logins
for i in {1..6}; do
  curl -X POST http://localhost:8000/api/admin/login \
    -H "Content-Type: application/json" \
    -d '{"username":"admin","password":"wrongpassword"}'
done

# After 5 attempts, account will be locked for 15 minutes
# Response will include lockout_info with remaining time
```

### Test 2FA Flow

```bash
# 1. Login (will return 2fa_required if enabled)
curl -X POST http://localhost:8000/api/admin/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"correctpassword"}'

# 2. Verify 2FA token
curl -X POST http://localhost:8000/api/auth/2fa/verify \
  -H "Content-Type: application/json" \
  -d '{"user_id":1,"token":"123456"}'
```

---

## 6️⃣ Monitoring & Maintenance

### View Security Events

```sql
-- Recent security events
SELECT * FROM audit_logs 
WHERE action LIKE 'SECURITY_%' 
ORDER BY timestamp DESC 
LIMIT 100;

-- Failed login attempts
SELECT * FROM audit_logs 
WHERE action = 'SECURITY_LOGIN_ATTEMPT' 
  AND details->>'success' = 'false'
ORDER BY timestamp DESC;

-- 2FA events
SELECT * FROM audit_logs 
WHERE action IN ('SECURITY_2FA_ENABLED', 'SECURITY_2FA_DISABLED', 'SECURITY_2FA_VERIFICATION_FAILED')
ORDER BY timestamp DESC;
```

### Check Account Lockout Status

```python
from security import get_security_middleware

security = get_security_middleware()

# Check if user is locked out
is_locked, remaining = security.account_lockout.is_locked_out('admin', '192.168.1.100')

if is_locked:
    print(f"Account locked for {remaining} seconds")
else:
    print("Account is active")
```

### Rotate Encryption Keys (Advanced)

```bash
# WARNING: This requires re-encrypting all data
# 1. Generate new key
python -c "import secrets; print(secrets.token_hex(32))"

# 2. Update .env with new PII_ENCRYPTION_KEY

# 3. Re-run migration with --re-encrypt flag (not yet implemented)
# For now, manual re-encryption required
```

---

## 7️⃣ Troubleshooting

### Issue: PII Encryption Not Working

**Symptoms:** Encryption errors or NULL values in encrypted columns

**Solution:**
```bash
# Verify PII_ENCRYPTION_KEY is set correctly
echo $PII_ENCRYPTION_KEY

# Should be exactly 64 characters (32 bytes in hex)
python -c "import os; key=os.getenv('PII_ENCRYPTION_KEY'); print(f'Length: {len(key)}')"
```

### Issue: 2FA Not Enforcing for Admins

**Symptoms:** Admin users can login without 2FA prompt

**Solution:**
```bash
# Check TWO_FACTOR_ENFORCED_FOR_ADMINS setting
grep TWO_FACTOR_ENFORCED_FOR_ADMINS .env

# Should be: true
# If false, change to true and restart server
```

### Issue: SSO Login Fails

**Symptoms:** OAuth2 callback returns error

**Solution:**
1. Verify redirect URIs match exactly (including http/https)
2. Check OAuth2 credentials are correct
3. Ensure scopes include 'openid email profile'
4. Check server logs for detailed error messages

### Issue: Password History Not Working

**Symptoms:** Users can reuse old passwords

**Solution:**
```sql
-- Verify password_history table exists
SELECT COUNT(*) FROM password_history;

-- If table doesn't exist, restart server to trigger table creation
-- Or run manually:
CREATE TABLE password_history (
    id SERIAL PRIMARY KEY,
    user_id INT NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(user_id) REFERENCES users(id)
);
```

---

## 8️⃣ Production Deployment Checklist

Before deploying to production:

- [ ] Generate unique, secure keys for all environment variables
- [ ] Run PII encryption migration on production database
- [ ] Enable 2FA enforcement for all admin accounts
- [ ] Configure SSO providers with production URLs
- [ ] Test account lockout functionality
- [ ] Verify password policy is enforced
- [ ] Setup monitoring for security events
- [ ] Configure HTTPS enforcement (`FORCE_HTTPS=true`)
- [ ] Test backup code generation and recovery
- [ ] Document emergency access procedures
- [ ] Train admin users on 2FA usage
- [ ] Create user communication about new security requirements

---

## 📚 Additional Resources

### Documentation Files
- `SECURITY_ENHANCEMENTS_SUMMARY.md` - Complete implementation details
- `API_DOCUMENTATION.md` - Updated API endpoints
- `.env.example` - Full list of configuration options

### External References
- [NIST SP 800-63B](https://pages.nist.gov/800-63-3/sp800-63b.html) - Digital Identity Guidelines
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [Google Authenticator](https://support.google.com/accounts/answer/1066447) - User guide
- [Cryptography Library Docs](https://cryptography.io/en/latest/) - PII encryption reference

### Support
For issues or questions, check:
1. Application logs for detailed error messages
2. Audit logs in database for security events
3. Environment variable configuration
4. Database schema and connectivity

---

**Last Updated:** April 3, 2026  
**Version:** 1.0
