
# 🚀 DefectDojo Keycloak OIDC SSO Integration

> **Seamless SSO, Secure Logout, and Group Mapping for DefectDojo with Keycloak!**

---

## 🐞 Problem Statement

DefectDojo Community Edition does **not** natively support Single Logout (SLO) with Keycloak. This means users who log out from DefectDojo remain logged in to Keycloak and other OIDC clients, creating security and usability gaps. This project bridges that gap by providing:

- 🔒 True SSO experience with OIDC
- 🔄 Backchannel & Frontchannel Logout support
- 👥 Automatic Keycloak Groups Mapping

---

## 📦 Project Overview

This integration extends DefectDojo to support advanced OIDC features with Keycloak, focusing on:

- **Backchannel Logout**: Secure server-to-server session termination
- **Frontchannel Logout**: User-initiated logout with SSO propagation
- **Groups Mapping**: Sync Keycloak groups to DefectDojo groups, with role assignment

All core logic is implemented in [`docker/local_settings.py`](docker/local_settings.py).

---

## 🔄 Backchannel & Frontchannel Logout

### 🛰️ Backchannel Logout
When a user logs out from Keycloak or another OIDC client, Keycloak sends a backchannel logout request to DefectDojo (`/keycloak/backchannel/logout/`). This integration:
- Validates the logout token
- Finds the corresponding DefectDojo user
- Terminates all active sessions for that user
- Logs the event for auditing

### 🌐 Frontchannel Logout
When a user clicks "Logout" in DefectDojo, the middleware intercepts the request and:
- Logs out the user locally
- Redirects to Keycloak's logout endpoint
- Ensures the user is logged out from all SSO-connected apps

---

## 👥 Groups Mapping

- Automatically synchronizes Keycloak groups (from the `groups` claim in the OIDC token) to DefectDojo groups
- Assigns the `Reader` role to users in mapped groups
- Removes users from DefectDojo groups if they are no longer present in the Keycloak token
- Ensures group membership is always up-to-date with Keycloak

---

## 🛠️ Quick Start Tutorial

### 1️⃣ Edit Environment Variables & Configuration
- Update all environment variables, URLs, domains, and parameters in `docker-compose.yaml` and `docker/local_settings.py` to match your environment.
- Example variables:
   - `DD_SITE_URL`, `KC_BASE_URL`, `KC_REALM_NAME`, `KC_CLIENT_ID`, etc.

### 2️⃣ Start DefectDojo
Run the following command to start all services:
```bash
docker-compose up -d
```

### 3️⃣ Configure Keycloak
- **Backchannel Logout URL**: Set in your Keycloak client to:
   ```
   https://your-defectdojo-domain/keycloak/backchannel/logout/
   ```
- **Group Mapper**: In your Keycloak client, create a group mapper:
   - Mapper type: **Group**
   - Token claim name: `groups`

### 4️⃣ Test & Done!
- Log in to DefectDojo using Keycloak SSO
- Log out from DefectDojo or Keycloak and verify sessions are terminated everywhere
- Check group memberships are synced automatically

---

## 🤝 How to Contribute

We welcome contributions! To get started:
1. 🍴 **Fork** this repository
2. 🌱 **Create a branch** for your feature or bugfix
3. 📝 **Submit a pull request** with a clear description
4. 💬 For major changes, open an issue first to discuss your proposal

Please follow best practices and ensure your code is well-documented. All contributions, suggestions, and feedback are appreciated!

---

## 📄 License

This project is licensed under the MIT License. See [`LICENSE.md`](LICENSE.md) for details.

---

Maintainer: **O. Midiyanto**

Made with ❤️ for the DefectDojo & Keycloak community.