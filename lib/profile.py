from common import *
def delete_profile(name, yes=False):
    if not name:
        raise RuntimeError("profile name is required")
    if not yes:
        confirm = input(f"Delete profile {name}? (y/N): ").strip().lower()
        if confirm != "y":
            print("Cancelled.")
            return
    run(["hermes", "profile", "delete", name, "-y"], capture=False)
    print(f"Deleted profile: {name}")


def cmd_delete_profile(args):
    name = getattr(args, "name", None)
    if not name:
        name = getattr(args, "profile", None)
    delete_profile(name, yes=getattr(args, "yes", False))


def cmd_profile(args):
    name = args.name
    if getattr(args, "delete", False):
        delete_profile(name, yes=getattr(args, "yes", False))
        return
    api_key = args.api_key
    base_url = args.base_url
    model = args.model
    provider_arg = getattr(args, "provider", None)
    home = profile_home(name)
    is_new = not os.path.isdir(home)
    if is_new:
        if not model:
            raise RuntimeError("model (-m) is required when creating a new profile")
        print(f"Creating profile: {name}")
        run(["hermes", "profile", "create", name, "--no-skills"])
    if provider_arg:
        provider = provider_arg
    elif base_url:
        provider = infer_provider(base_url)
    elif is_new:
        provider = infer_provider_from_model(model)
    else:
        out, _ = run(["hermes", "-p", name, "config", "get", "model.provider"], check=False)
        provider = out.strip() or "openai"
    if base_url or is_new or api_key:
        print(f"Configuring {name}: {provider}" + (f" / {model}" if model else ""))
        run(["hermes", "-p", name, "config", "set", "model.provider", provider])
    if model:
        run(["hermes", "-p", name, "config", "set", "model.default", model])
    if base_url:
        run(["hermes", "-p", name, "config", "set", "model.base_url", base_url])
    if api_key:
        run(["hermes", "-p", name, "auth", "add", provider, "--type", "api-key", "--api-key", api_key])
        print(f"Stored API key for {provider}")
    out, _ = run(["hermes", "-p", name, "config", "get", "model.provider"], check=False)
    print("provider:", out.strip())
    out, _ = run(["hermes", "-p", name, "config", "get", "model.default"], check=False)
    print("model:   ", out.strip())
    ensure_global_skills_visible(name)
    if is_new:
        sync_mcp_servers(name)
    print(f"Profile ready: {name}")

# Aliases for alternative naming
remove_profile = delete_profile
cmd_remove_profile = cmd_delete_profile
cmd_profile_delete = cmd_delete_profile
cmd_profile_remove = cmd_delete_profile


