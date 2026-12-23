# VPN and Access Management Policy

Version: 2.0 | Effective Date: 2026-01-15

## 1. Corporate VPN Setup

GoAified uses WireGuard for corporate VPN access. New employees receive a device-bound VPN profile during IT onboarding. If your VPN disconnects frequently or your profile expires, raise an IT ticket specifying your office location and operating system.

## 2. Multi-Factor Authentication (MFA)

Hardware security keys (YubiKey) or TOTP authenticator apps are mandatory for Google Workspace, GitHub, AWS, and internal admin dashboards. SMS-based OTP is not permitted as a primary second factor.

## 3. Password Reset and Account Lockout

Locked accounts or forgotten SSO passwords are reset by IT Support after live video verification with the employee. IT Support never sends plaintext passwords over chat or email; temporary reset links expire after 15 minutes.

## 4. System Access Requests

Access to client repositories, production logs, or new SaaS workspaces follows least-privilege principles. Submit an IT ticket with the target system name, required role, and manager approval. Temporary elevated access expires automatically after 24 hours.
