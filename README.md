# Assist Ack Augment

A Home Assistant custom integration that decides when Assist should play the built-in acknowledge beep instead of speaking after a successful local command.

Home Assistant already beeps when every target is in the same area as the voice satellite. This integration keeps that as the default, and lets you opt into a global beep or a filter by domain, area, or entity.

It does **not** replace the conversation agent. The built-in agent still handles the command and still shows the usual text in the chat UI. The integration wraps the Assist pipeline check that already chooses the beep.

## Requirements

Home Assistant 2025.10 or newer (when the acknowledge beep was added).

Only applies when the **built-in** Home Assistant conversation agent handled the turn, including pipelines that prefer local intents and fall back to an LLM.

## Install

### Marketplace

1. In Home Assistant, open **Settings → Marketplace**.
2. Choose **Add from link** and paste `https://github.com/rjroch/assist_ack_augment`.
3. Install **Assist Ack Augment**, then add it under **Settings → Devices & services**.

### Manual

Copy `custom_components/assist_ack_augment` into your Home Assistant `custom_components` folder and restart. On Home Assistant 2026.3 or newer, the icon in `brand/` shows up in Devices & services without a brands-repo submission.

If you previously installed this as **Assist Acknowledge**, remove that integration and the old `custom_components/assist_acknowledge` folder first. Settings are not migrated.

## Configuration

| Mode | When Assist beeps |
| --- | --- |
| Same area as the satellite | Stock Home Assistant behavior. Default. |
| Every successful local action | Any `action_done` command with at least one matched entity. |
| Only selected domains, areas, or entities | Beep only if **every** matched entity is in the allowlist. |

In filter mode, an entity matches if **any** of these is true:

- its domain is listed (for example `light`, `switch`)
- its area is listed
- its entity ID is listed

A mixed command (a listed light and an unlisted lock) still gets a spoken reply.

Questions, errors, unmatched intents, sentence-trigger automations, and LLM-generated replies still speak.

## Logs

Each voice command logs one line under `custom_components.assist_ack_augment`, including the decision (`beep`, `speak`, or `same_area`), mode, and targeted entities.

1. **Settings → System → Logs**
2. Search for `assist_ack_augment`

On startup you should see `Assist Ack Augment already hooked` or `Wrapped` for `recognize_intent`, `text_to_speech`, and related pipeline methods. After a command you should see `Acknowledge decision=...`.

To keep those messages around, add this to `configuration.yaml` and restart:

```yaml
logger:
  logs:
    custom_components.assist_ack_augment: info
```

If the hook never installed, Home Assistant also creates a repair.

After copying an updated version of this integration, restart Home Assistant, then open the integration and press **Configure** and save your filter again so the settings are stored.

## Limitations

- The wrap uses internal Assist pipeline methods. A Home Assistant upgrade can break the hook. The integration then logs a repair and leaves stock same-area beeps in place.
- The beep is the bundled `acknowledge.mp3`. This integration does not replace the sound file.
- One config entry applies to every satellite.

## Development

```bash
PYTHONPATH=. python -m unittest discover -s tests -v
```
