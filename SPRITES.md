# Novi v6 on three existing Sprites

Use a trusted machine with a current authenticated flyctl, Python 3.10+ and access to the three existing Sprites. Confirm trial limits, the Box connector scope and a dedicated empty Box folder before running. Waking a machine can consume usage. This tool never provisions, restores, forks or destroys a Sprite and never changes URL visibility. It requires the names fork-yourself-stay, fork-yourself-leap and fork-yourself.

1. Record the current base http service command, working directory, environment and visibility privately for rollback. Keep both forks private. Check that Python 3.10+ is available on each and check the original profile.

```sh
export FLY_ORG='your-organization'
python3 scripts/sprites_v6.py check
bash scripts/setup_sprite.sh
```

2. Set the **connector identifier**, not an OAuth token, and the numeric ID of a new folder. Use an operator-verified FY_CHECKPOINT only when the original Maya files really came from that checkpoint. The version of this app does not identify a checkpoint.

```sh
export BOX_CONNECTOR_ID='connector-id'
export BOX_FOLDER_ID='numeric-folder-id'
python3 scripts/sprites_v6.py prepare
```

The command creates a new /home/sprite/novi-v6 directory on each disk, uploads a small app bundle, checks the full Maya profile, then executes one Python worker on each machine using flyctl. Each worker sends its own Markdown through the Box connector. A file with the same name can receive a new version. The two private results transfer through the operator's machine to the base. Check for three distinct Box IDs. A mismatch stops activation. A read-back marked unavailable means the upload has an ID but its bytes could not be verified. Inspect the files in Box in that case.

If /home/sprite/fork-yourself/base_self.json is absent or just a marker, use **--stage-maya** on prepare and activate. This writes a separate fictional Maya fixture and labels it staged. It cannot establish checkpoint ancestry. Use a fresh **--release novi-v6-b** on both commands after a partial preparation. Originals remain intact. No step cleans up remote files automatically.

3. When ready to replace the base http service, use the same environment, release and options as prepare. This affects the existing demo immediately if the URL is already public.

```sh
python3 scripts/sprites_v6.py activate
```

Activation rechecks the captures and Later receipt and registers only the base http service on port 8080. Review the service status and logs in the dashboard. If necessary, start the registered service. Verify that only the base URL is public before sharing. Restore the previously saved http service definition to roll back.

4. On a separate machine without a session, test the actual base URL. The first check uses GET only. The second can write or reuse Box dossiers and runs the local budget scenario.

```sh
python3 scripts/check_demo.py https://fork-yourself-car3b.sprites.app
python3 scripts/check_demo.py https://fork-yourself-car3b.sprites.app --run
```

Expect v6, two saved fork runs, Later live, three different Box IDs and the $5,200 gap. Direct HTTP mode instead expects three live endpoints. A simulated or partial result is unsuitable as proof of three Sprite runs. The public page exposes fictional profile values, labels, timestamps and receipt IDs. Keep secrets and personal data out of all fields.
