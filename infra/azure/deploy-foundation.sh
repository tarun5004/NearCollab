#!/usr/bin/env bash
set -euo pipefail

action="${1:-validate}"
case "$action" in
  validate|provision) ;;
  *) printf 'Usage: %s [validate|provision]\n' "$0" >&2; exit 2 ;;
esac

subscription="${AZURE_SUBSCRIPTION_ID:-$(az account show --query id --output tsv)}"
group="${AZURE_RESOURCE_GROUP:-rg-nearcollab-staging}"
template="$(dirname "$0")/staging-foundation.json"
environment_id="${AZURE_EXISTING_CONTAINER_APPS_ENVIRONMENT_ID:-}"

if [[ -z "$environment_id" ]]; then
  environments="$(az resource list --subscription "$subscription" \
    --resource-type Microsoft.App/managedEnvironments --query '[].id' --output tsv)"
  if [[ "$environments" == *$'\n'* ]]; then
    printf 'Multiple Container Apps environments found. Set AZURE_EXISTING_CONTAINER_APPS_ENVIRONMENT_ID to the intended resource ID.\n%s\n' "$environments" >&2
    exit 1
  fi
  environment_id="$environments"
fi

if [[ -n "$environment_id" ]]; then
  az resource show --ids "$environment_id" \
    --api-version 2024-03-01 \
    --query '{name:name, region:location, state:properties.provisioningState, publicNetworkAccess:properties.publicNetworkAccess, internal:properties.vnetConfiguration.internal}' \
    --output json | python3 -c '
import json
import sys

environment = json.load(sys.stdin)
name = environment["name"]
region = environment["region"]
state = environment["state"] or "unknown"
if state != "Succeeded":
    sys.exit(f"Container Apps environment {name} in {region} reported state {state}.")
print(f"Reusing Container Apps environment {name} in {region}.")
if environment.get("internal") or environment.get("publicNetworkAccess") == "Disabled":
    print("Existing environment uses private ingress. A public demo URL needs a different ingress setup.")
'
else
  printf 'No existing Container Apps environment found. Validating a new Consumption environment in East Asia.\n'
fi

options=(--subscription "$subscription" --resource-group "$group" --template-file "$template"
  --parameters "existingContainerAppsEnvironmentId=$environment_id" --only-show-errors)

az deployment group validate "${options[@]}" --output none
printf 'Azure validation passed.\n'

if [[ "$action" == provision ]]; then
  az deployment group create "${options[@]}" --name nearcollab-staging-foundation \
    --query '{State:properties.provisioningState,AppEnvironment:properties.outputs.containerAppsEnvironmentId.value,Storage:properties.outputs.storageAccountName.value}' \
    --output json
fi
