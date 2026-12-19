<#ftl output_format="plainText">
<#assign appMatch = link?matches(".*[?&]client_id=([^&]+).*")>
<#assign appKey = "appName." + (appMatch?then(appMatch[0]?groups[1], ""))>
<#assign appName = msg(appKey)>
<#if appName == appKey><#assign appName = msg("appName.default")></#if>
${msg("emailVerificationBody", link, linkExpiration, realmName, linkExpirationFormatter(linkExpiration), appName)}
