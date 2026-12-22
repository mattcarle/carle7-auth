<#-- Overrides keycloak.v2. After "Forgot password?", Keycloak returns to this login page with an "email sent" notice above the
     login form, which reads as if the user should now enter a password. In that state show a "Check your email" panel instead. -->
<#assign emailSent = message?has_content && message.type == "success" && message.summary == msg("emailSentMessage")>
<#import "template.ftl" as layout>
<#import "field.ftl" as field>
<#import "buttons.ftl" as buttons>
<#import "social-providers.ftl" as identityProviders>
<#import "passkeys.ftl" as passkeys>
<@layout.registrationLayout displayMessage=!emailSent && !messagesPerField.existsError('username','password') displayInfo=!emailSent && realm.password && realm.registrationAllowed && !registrationDisabled??; section>
<!-- template: login.ftl -->

    <#if section = "header">
        <#if emailSent>${msg("emailSentTitle")}<#else>${msg("loginAccountTitle")}</#if>
    <#elseif section = "form" && emailSent>
        <div id="kc-email-sent">
            <p>${msg("emailSentBody")}</p>
            <p><a id="kc-back-to-login" href="${url.loginRestartFlowUrl}">${msg("backToLogin")}</a></p>
        </div>
    <#elseif section = "form">
        <div id="kc-form">
          <div id="kc-form-wrapper">
            <#if realm.password>
                <form id="kc-form-login" class="${properties.kcFormClass!}" onsubmit="login.disabled = true; return true;" action="${url.loginAction}" method="post" novalidate="novalidate">
                    <#if !usernameHidden??>
                        <#assign label>
                            <#if !realm.loginWithEmailAllowed>${msg("username")}<#elseif !realm.registrationEmailAsUsername>${msg("usernameOrEmail")}<#else>${msg("email")}</#if>
                        </#assign>
                        <@field.input name="username" label=label error=messagesPerField.getFirstError('username','password')
                            autofocus=true autocomplete="${(enableWebAuthnConditionalUI?has_content)?then('username webauthn', 'username')}" value=login.username!'' />
                        <@field.password name="password" label=msg("password") error="" forgotPassword=realm.resetPasswordAllowed autofocus=usernameHidden?? autocomplete="current-password">
                            <#if realm.rememberMe && !usernameHidden??>
                                <@field.checkbox name="rememberMe" label=msg("rememberMe") value=login.rememberMe?? />
                            </#if>
                        </@field.password>
                    <#else>
                        <@field.password name="password" label=msg("password") forgotPassword=realm.resetPasswordAllowed autofocus=usernameHidden?? autocomplete="current-password">
                            <#if realm.rememberMe && !usernameHidden??>
                                <@field.checkbox name="rememberMe" label=msg("rememberMe") value=login.rememberMe?? />
                            </#if>
                        </@field.password>
                    </#if>

                    <input type="hidden" id="id-hidden-input" name="credentialId" <#if auth.selectedCredential?has_content>value="${auth.selectedCredential}"</#if>/>
                    <@buttons.loginButton />
                </form>
            </#if>
            </div>
        </div>
        <@passkeys.conditionalUIData />
    <#elseif section = "socialProviders" >
        <#if realm.password && social.providers?? && social.providers?has_content>
            <@identityProviders.show social=social/>
        </#if>
    <#elseif section = "info" >
        <#if realm.password && realm.registrationAllowed && !registrationDisabled??>
            <div id="kc-registration-container">
                <div id="kc-registration">
                    <span>${msg("noAccount")} <a href="${url.registrationUrl}">${msg("doRegister")}</a></span>
                </div>
            </div>
        </#if>
        <#-- "Try it without registering": a second form that posts the shared Demo account's (public) credentials to this
             login's own action, so one click logs in. Only for clients with the demo_login attribute (see
             tools/generate_realms.py, which also defines the account: keep the two in step). -->
        <#if ((client.getAttribute("demo_login"))!"") == "true">
            <div id="kc-demo-login">
                <form action="${url.loginAction}" method="post">
                    <input type="hidden" name="username" value="demo@carle7.com" />
                    <input type="hidden" name="password" value="demo-try-it-out" />
                    <span>${msg("demoPrompt")} <button type="submit" id="kc-demo-login-button" class="pf-v5-c-button pf-m-link pf-m-inline">${msg("demoLogin")}</button></span>
                </form>
            </div>
        </#if>
    </#if>

</@layout.registrationLayout>
