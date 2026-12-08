# Architecture Decision Records

| # | Decision | Status |
| --- | --- | --- |
| 0001 | [Rebuild as a layered engine instead of patching v2](0001-rebuild-as-layered-engine.md) | Accepted |
| 0002 | [Keep Python for the engine; manage it with uv; serve with FastAPI](0002-python-uv-fastapi.md) | Accepted |
| 0003 | [Own the BLE transport and protocol encoders; drop the idotmatrix dependency](0003-own-ble-transport.md) | Accepted |
| 0004 | [Latest-frame-wins device scheduler](0004-latest-frame-wins.md) | Accepted |
| 0005 | [Bake deterministic animations to GIFs the panel plays natively](0005-clips-baked-to-native-gif.md) | Accepted |
| 0006 | [Apps are plugins with pydantic settings; the UI is generated from the schema](0006-schema-driven-apps.md) | Accepted |
| 0007 | [Studio in React + TypeScript + Vite + Tailwind v4, frames over one WebSocket](0007-react-vite-tailwind-studio.md) | Accepted |
| 0008 | [MCP server is a thin client over the engine's HTTP API](0008-mcp-as-http-client.md) | Accepted |
| 0009 | [Pace packets and use the panel's acks for flow control](0009-paced-writes-and-ack-flow-control.md) | Accepted |
| 0010 | [Provider events and Autopilot are engine-level](0010-events-and-autopilot-in-engine.md) | Accepted |
| 0011 | [Host the whole engine on an Android phone as an app (Chaquopy + a Kotlin BLE bridge)](0011-android-host-app.md) | Proposed |
| 0012 | [A web app: the real engine in the browser (Pyodide) with a Web Bluetooth bridge](0012-web-app-pyodide.md) | Accepted |
| 0013 | [The user may release the panel; the engine never lets go on its own](0013-user-release-of-the-panel.md) | Accepted |
| 0014 | [Living specs beside the code, and one pull request per change](0014-living-specs-and-pr-per-change.md) | Proposed |
| 0015 | [Hand the panel over between DeskDots, cleanly, with one button](0015-panel-handover-between-deskdots.md) | Proposed |
| 0016 | [Let the phone sleep when there is nothing to drive](0016-android-power-model.md) | Proposed |
| 0017 | [Sign each release's checksums.txt; the apps install only what the owner signed](0017-signed-release-checksums.md) | Proposed |
| 0018 | [Select the panel dialect with `panel`, separate from the radio](0018-panel-dialect.md) | Proposed |

New decisions: copy the format, next number, status `Proposed` → `Accepted`. Never rewrite an accepted ADR; supersede it.
