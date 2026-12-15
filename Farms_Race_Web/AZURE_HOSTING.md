# Online hosting (preview)

The online service supports multiple independent games in one process. Choose
single player, host multiplayer, join with a connection string, or continue
using the host's private recovery code. Each game has two to four factions.
Multiplayer human seats must be claimed and ready; changing settings or seats
resets readiness. A published connection string grants access to that game, so
share it only with its players. Keep both host and player recovery codes private.

Games are checkpointed after state changes. **Save and stop** disconnects the
game after its checkpoint is stored. After a server restart, each host must
restore their game with their private host recovery code; guests can then
reconnect with the same connection string and their private player reconnect
code. Battle response timers pause while a game is offline. If saving fails,
the game pauses and the host must use **Retry saving**.

This is a small private-game service, not a hardened public hosting platform.
It limits the number of active rooms and creation attempts, but has no user
accounts or guaranteed protection against abusive traffic. Rooms without an
active session for two hours are removed from memory; started games can be
restored from their latest checkpoint. An unstarted lobby is not saved. Keep
the app at exactly one replica: rooms are process-local, and multiple replicas
would break game isolation and synchronization.

## Lower-cost Azure App Service option

`azure/app-service.bicep` deploys a preview using the Free
F1 Linux App Service tier and private Blob storage. It deploys Python source,
so no container registry or Docker build is required. East US appears in this
subscription's list of F1 Linux regions, but deployment was rejected there
because this subscription has zero F1 quota. The app was deployed to West
US 2 after validation and approval.

The F1 plan itself is free, while Blob storage and operations can still
incur charges. For example, 100,000 writes at the East US Hot LRS retail rate
of approximately $0.05 per 10,000 cost about $0.50 before free allowances;
storage is approximately $0.0208 per GB-month. Traffic, other resources and
usage may add charges. Neither this estimate nor a budget alert is a spending
cap.

F1 is for development and testing, with no SLA. Microsoft lists 165 MB/day
outgoing bandwidth and limited CPU; exceeding those quotas stops the app until
the quota resets. The service compresses responses and avoids retransmitting
unchanged state, but two simultaneous games and actual daily bandwidth and CPU
usage should be monitored on Azure. Two concurrent games and checkpoint
recovery were tested on the deployed app. The app can be interrupted or
restarted when idle; hosts must restore started games using their recovery
codes. Unstarted lobbies are not persisted.

For a new deployment, after cost approval, deploy the template to a resource group with
unique `appName` and `storageName` values, then deploy a source ZIP rooted at
this directory using `az webapp deploy --type zip`. The template enables
build automation so Azure installs `requirements.txt`; never include local
checkpoints, credentials, or cache folders in the ZIP. Wait for the managed
identity's storage permission to propagate. Test HTTPS, concurrent games,
checkpoint recovery and F1 quotas before relying on it. Use
`azure/control-appservice.ps1` with `-Action start`, `stop`, or `status`, plus
the subscription, resource group and app name, to control the site. Stopping
does not delete saved games or stop storage charges.

### GitHub deployment

The GitHub Actions workflow tests pull requests and changes to `main`. Once a
change is merged into `main`, it deploys the tested revision if the App
Service is running and its HTTPS health check succeeds. It authenticates using a dedicated managed identity and
GitHub OpenID Connect; no Azure password or publishing profile is stored in
GitHub. The identity's federated credential is restricted to the canonical
repository's `main` branch, and its Website Contributor role is scoped to the
game app. The repository variables `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`,
`AZURE_SUBSCRIPTION_ID`, `AZURE_RESOURCE_GROUP`, and `AZURE_WEBAPP_NAME` select
the identity and app.

If the app is stopped or its health check fails, the workflow reports that
deployment is deferred and does not start it. The latest merged code remains
in `main`. To deploy it later, start the app and confirm it is healthy, then
open the canonical repository's **Actions** tab, select
**Test and deploy Azure game**, and choose **Run workflow** on `main`. A
manual run also runs the tests. A newer `main` commit supersedes an older
workflow run; a failed test or deployment must be addressed and retried.

Deployment restarts the app and interrupts active games. Ask hosts to save and
stop their games first and keep their recovery codes. Do not stop the app while
a deployment is in progress: the status check and deployment are separate
operations. App Service and workflow failures can prevent deployment; inspect
the Actions run rather than assuming a merge or manual run was published.

See Microsoft's [App Service quotas](https://learn.microsoft.com/en-us/azure/app-service/web-sites-monitor)
and [service limits](https://learn.microsoft.com/en-us/azure/azure-resource-manager/management/azure-subscription-service-limits#azure-app-service-limits).

## Alternative: Container Apps design and cost

The supplied template uses a single Consumption Container App, a private
locally redundant Blob container, a managed identity, and a capped Log
Analytics workspace. It expects an **existing private Azure Container Registry
in the same resource group**. The app starts with one replica; stop it
explicitly when not playing. Scale-to-zero is not a substitute for stopping:
requests can wake a scaled-to-zero app.

For illustration, at 16 hours per month, one 0.25-vCPU / 0.5-GiB replica uses
14,400 vCPU-seconds and 28,800 GiB-seconds, below the published monthly
Container Apps grants if the subscription has sufficient unused grant.
Eight continuously polling players at 750 ms for 16 hours generate about
614,400 state requests, before assets, probes, or other activity.

Blob writes are not free: East US Hot LRS retail pricing is approximately
$0.05 per 10,000 writes and $0.0208 per GB-month. For example, 100,000
checkpoint writes are about $0.50 before any free allowances. Actual writes,
storage, network, build, and log charges vary.

**The registry keeps charging while the game is stopped.** East US Basic ACR
is approximately $0.1666/day (about $5 per 30 days). Microsoft's student offer
lists one Standard registry free for 12 months for eligible new customers;
eligibility and remaining offer period must be verified for the subscription.
Without that benefit, Standard is approximately $0.6666/day (about $20 per
30 days). Do not assume the benefit applies. See [Container Apps pricing](https://azure.microsoft.com/en-us/pricing/details/container-apps/),
[ACR pricing](https://azure.microsoft.com/en-us/pricing/details/container-registry/),
[Azure for Students](https://azure.microsoft.com/en-us/free/students/), and
the [Azure retail prices API](https://prices.azure.com/api/retail/prices).

For either option, budget notifications are delayed alerts, **not a spending cap**, do not
automatically stop resources, and do not directly track a remaining credit
balance. Other Azure usage shares subscription free grants. Check Cost
Management and the Education Hub regularly. Do not deploy until the owner
approves the estimate, the registry choice, and the budget notification
amount. The alternative Container Apps template has not been validated by a
live Azure deployment.

## Deployment outline

These commands change Azure resources and may incur costs. Run only after
approval. They require Azure CLI, an authorized subscription, a resource group
in East US, a private ACR containing the image, and permission to create role
assignments. Build the image from this directory using the included Dockerfile
and push it to that registry. ACR Tasks may also be used for the build, but
their charges and free allowance must be checked first. Do not publish the
image to a public registry.

Deploy `azure/main.bicep` to the resource group, supplying `storageName`,
`registryName`, and `imageName`. The registry must permit the assigned
identity's `AcrPull` role; the identity also receives Blob Data Contributor
only on the checkpoint container. Role propagation can take time. The
template starts the app immediately and outputs its HTTPS URL and resource ID.
Test save/recovery and the `/health` endpoint before sharing the URL.

The optional `azure/budget.bicep` creates a subscription-wide monthly cost
budget with actual and forecast alerts. Specify an approved monthly amount and
the first day of the current month; omit `contactEmail` to enter it securely
when prompted. This budget does not replace checking the remaining credit and
does not stop the app.

## Start and stop

Save and stop each game first. From PowerShell, use the specific subscription
and resource-group values chosen at deployment:

```powershell
.\azure\control.ps1 -Action stop -SubscriptionId <subscription-id> -ResourceGroup <resource-group>
.\azure\control.ps1 -Action status -SubscriptionId <subscription-id> -ResourceGroup <resource-group>
.\azure\control.ps1 -Action start -SubscriptionId <subscription-id> -ResourceGroup <resource-group>
```

The stop command waits for the app's `Stopped` status. The start command waits
for `Running` and checks `/health`. The site is unavailable while stopped.
Blob storage, the registry, logs, and any other resources remain and may still
cost money. Deleting a storage account deletes saved games; deleting the
registry deletes its images. Do not delete either without an explicit backup
and approval.
