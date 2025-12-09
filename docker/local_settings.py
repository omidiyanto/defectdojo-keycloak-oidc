import logging
import os
from django.utils.deprecation import MiddlewareMixin
from django.http import HttpResponse
from django.shortcuts import redirect
from django.contrib.auth import logout as auth_logout
import jwt
from django.conf import settings

logger = logging.getLogger(__name__)
backchannel_logger = logging.getLogger("dojo.backchannel")

# ------------------------------------------------------------------------------
# 1. GROUP SYNC LOGIC (Strict + Reader Role)
# ------------------------------------------------------------------------------
def sync_keycloak_groups_final(backend, user, response, *args, **kwargs):
    from dojo.models import Dojo_Group, Dojo_Group_Member, Role

    if backend.name not in ['keycloak', 'oidc', 'keycloak-oauth2']:
        return

    raw_groups = response.get('groups', [])
    if not raw_groups:
        return

    kc_group_names = [str(g).lstrip('/') for g in raw_groups]

    try:
        target_role = Role.objects.get(name='Reader')
    except Role.DoesNotExist:
        logger.error("KEYCLOAK SYNC FATAL: Role 'Reader' not found in database.")
        return

    for name in kc_group_names:
        try:
            group_obj = Dojo_Group.objects.get(name=name)
            Dojo_Group_Member.objects.get_or_create(
                group=group_obj,
                user=user,
                defaults={'role': target_role}
            )
        except Dojo_Group.DoesNotExist:
            pass
        except Exception as e:
            logger.error(f"KEYCLOAK SYNC ERROR add group '{name}': {e}")

    current_memberships = Dojo_Group_Member.objects.filter(user=user)
    for membership in current_memberships:
        if membership.group.name not in kc_group_names:
            group_name = membership.group.name
            membership.delete()
            logger.info(f"KEYCLOAK SYNC: Removed user {user.username} from group '{group_name}'")

SOCIAL_AUTH_PIPELINE = (
    "social_core.pipeline.social_auth.social_details",
    "dojo.pipeline.social_uid",
    "social_core.pipeline.social_auth.auth_allowed",
    "social_core.pipeline.social_auth.social_user",
    "social_core.pipeline.user.get_username",
    "social_core.pipeline.social_auth.associate_by_email",
    "dojo.pipeline.create_user",
    "dojo.pipeline.modify_permissions",
    "social_core.pipeline.social_auth.associate_user",
    "social_core.pipeline.social_auth.load_extra_data",
    "social_core.pipeline.user.user_details",
    "dojo.settings.local_settings.sync_keycloak_groups_final",
    "dojo.pipeline.update_azure_groups",
    "dojo.pipeline.update_product_access",
)

# ------------------------------------------------------------------------------
# 2. BACKCHANNEL-LOGOUT KEYCLOAK (Server to Server)
# ------------------------------------------------------------------------------
class KeycloakBackchannelLogoutMiddleware(MiddlewareMixin):
    def process_request(self, request):
        if request.path == '/keycloak/backchannel/logout/' and request.method == 'POST':
            backchannel_logger.warning("KEYCLOAK BACKCHANNEL: Received logout request...")
            try:
                from django.contrib.sessions.models import Session
                from social_django.models import UserSocialAuth
                from django.utils import timezone

                token_string = request.POST.get('logout_token')
                if not token_string:
                    return HttpResponse("No token", status=400)

                decoded_logout_token = jwt.decode(token_string, options={"verify_signature": False})
                kc_sub_target = decoded_logout_token.get('sub')

                if not kc_sub_target:
                    return HttpResponse("No sub in token", status=400)

                backchannel_logger.warning(f"KEYCLOAK BACKCHANNEL: Target Logout UUID (sub): {kc_sub_target}")

                user_to_logout = None
                candidates = UserSocialAuth.objects.filter(provider__in=['keycloak', 'oidc'])

                for candidate in candidates:
                    access_token = candidate.extra_data.get('access_token')
                    if access_token:
                        try:
                            decoded_access_token = jwt.decode(access_token, options={"verify_signature": False})
                            user_sub = decoded_access_token.get('sub')
                            if user_sub == kc_sub_target:
                                user_to_logout = candidate.user
                                backchannel_logger.warning(f"MATCH FOUND: UUID {kc_sub_target} owned by user '{candidate.uid}'")
                                break

                        except Exception:
                            continue

                if not user_to_logout:
                    backchannel_logger.error(f"KEYCLOAK BACKCHANNEL: FAILED. No matched user with UUID {kc_sub_target}")
                    return HttpResponse("User not found", status=404)

                active_sessions = Session.objects.filter(expire_date__gte=timezone.now())
                count = 0
                for session in active_sessions:
                    session_data = session.get_decoded()
                    if str(session_data.get('_auth_user_id')) == str(user_to_logout.id):
                        session.delete()
                        count += 1

                backchannel_logger.warning(f"KEYCLOAK BACKCHANNEL: SUCCESS. {count} session has been deleted for {user_to_logout.username}.")
                return HttpResponse("OK", status=200)

            except Exception as e:
                backchannel_logger.error(f"KEYCLOAK BACKCHANNEL ERROR: {e}")
                return HttpResponse(f"Server Error: {e}", status=500)
        return None

# ------------------------------------------------------------------------------
# 3. FRONT-CHANNEL LOGOUT INTERCEPTOR (Middleware Paksa Redirect)
# ------------------------------------------------------------------------------
class ForceKeycloakLogoutMiddleware(MiddlewareMixin):
    def process_request(self, request):
        if request.path == '/logout':
            logger.info("CUSTOM MIDDLEWARE: Intercepting /logout request")    
            if hasattr(request, 'user') and request.user.is_authenticated:
                logger.info(f"CUSTOM MIDDLEWARE: Logging out user {request.user.username} locally")
                try:
                    auth_logout(request)
                except Exception as e:
                    logger.error(f"CUSTOM MIDDLEWARE ERROR during auth_logout: {e}")
            target_url = getattr(settings, 'LOGOUT_REDIRECT_URL', '/login')
            logger.info(f"CUSTOM MIDDLEWARE: Forcing redirect to {target_url}")
            
            return redirect(target_url)
        return None

# ------------------------------------------------------------------------------
# 4. MIDDLEWARE REGISTRATION (CRITICAL ORDER)
# ------------------------------------------------------------------------------
if 'MIDDLEWARE' in locals():
    # Backchannel
    mw_backchannel = 'dojo.settings.local_settings.KeycloakBackchannelLogoutMiddleware'
    if mw_backchannel not in MIDDLEWARE:
        MIDDLEWARE.insert(0, mw_backchannel)
    
    # Frontchannel 
    mw_frontchannel = 'dojo.settings.local_settings.ForceKeycloakLogoutMiddleware'
    if mw_frontchannel not in MIDDLEWARE:
        MIDDLEWARE.append(mw_frontchannel)


# ------------------------------------------------------------------------------
# 5. CONFIGURATION VARIABLES
# ------------------------------------------------------------------------------
KC_BASE_URL = "https://sso.omidiyanto.local"        
KC_REALM_NAME = "omidiyanto.local"                  
DOJO_SITE_URL = "https://defectdojo.omidiyanto.local"      
KC_CLIENT_ID = "defectdojo"                    
LOGOUT_REDIRECT_URL = f"{KC_BASE_URL}/realms/{KC_REALM_NAME}/protocol/openid-connect/logout?client_id={KC_CLIENT_ID}&post_logout_redirect_uri={DOJO_SITE_URL}"
logger.info(f"CUSTOM SETTINGS: Logout redirect set to {LOGOUT_REDIRECT_URL}")
