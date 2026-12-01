# Writes ..\.env from Terraform outputs. Run from the infra folder after "terraform apply".
$lines = @(
    "AZURE_OPENAI_ENDPOINT=$(terraform output -raw openai_endpoint)"
    "AZURE_OPENAI_API_KEY=$(terraform output -raw openai_key)"
    "CHAT_DEPLOYMENT=$(terraform output -raw chat_deployment)"
    "EMBEDDING_DEPLOYMENT=$(terraform output -raw embedding_deployment)"
    ""
    "SEARCH_ENDPOINT=$(terraform output -raw search_endpoint)"
    "SEARCH_ADMIN_KEY=$(terraform output -raw search_admin_key)"
    "SEARCH_INDEX=runbooks"
)
Set-Content -Path ..\.env -Value $lines -Encoding ascii
Write-Host "Wrote ..\.env with 7 settings. Keys are not printed."
