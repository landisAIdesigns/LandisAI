# PICARD — Home Operating System

PICARD is a personal AI-powered home operating system that unifies and intelligently manages every system inside a house. Instead of fragmented apps, PICARD acts as a central intelligence layer that understands commands, coordinates devices, analyzes data, and executes multi-step workflows.

## Architecture

The system runs on three Mac minis forming a distributed architecture:

| Node | Role |
|------|------|
| **Picard** | Orchestrator — interprets commands, maintains context, makes decisions |
| **Riker** | Operations — executes tasks across devices, routines, and integrations |
| **Worf** | Security & Monitoring — handles cameras, network health, alerts, stability |

## Agent Hierarchy

### Core Agents
- **Picard** — reasoning, orchestration
- **Riker** — execution
- **Worf** — security

### System / Infrastructure Agents
- **Data** — logs, storage, analytics
- **Geordi** — diagnostics
- **O'Brien** — networking
- **Scotty** — power systems
- **Tuvok** — rules and safeguards
- **Seven** — optimization and pattern detection

### Lifestyle Agents
- **Troi** — user preferences/context
- **Beverly** — comfort and sleep
- **Guinan** — guest/hosting logic
- **Neelix** — kitchen/food workflows
- **Paris** — arrival/departure coordination

### Environment Agents
- **Archer** — weather + sprinkler logic
- **Reed** — perimeter awareness
- **Sulu** — lighting + ambiance
- **Uhura** — communication (text/call/app)
- **LaForge** — GSPro golf analytics

## Directory Structure

```
picard/
├── core/                   # Core orchestration layer
│   ├── orchestrator.py     # Picard — top-level reasoning & dispatch
│   ├── executor.py         # Riker — task execution engine
│   └── sentinel.py         # Worf — security & monitoring
├── agents/                 # Specialized subagents
│   ├── system/             # Infrastructure agents
│   ├── lifestyle/          # Lifestyle agents
│   └── environment/        # Environment agents
├── home/                   # Digital twin model
│   ├── model.py            # Home/room/device structure
│   └── registry.py         # Device registry
├── integrations/           # External system connectors
│   ├── home_assistant.py   # Home Assistant integration
│   ├── gspro.py            # GSPro golf simulator
│   └── weather.py          # Local weather station
├── interfaces/             # User-facing interfaces
│   ├── sms.py              # SMS handler
│   ├── voice.py            # Phone call handler
│   └── app.py              # Mobile app API
├── config/                 # Configuration
│   ├── settings.py         # Global settings
│   └── nodes.py            # Node (Mac mini) configuration
└── main.py                 # Entry point
```

## Setup

```bash
pip install -r requirements.txt
cp config/settings.example.yaml config/settings.yaml
# Edit config/settings.yaml with your credentials and device mappings
python main.py
```

## Example Commands

```
"Goodnight"           → dims lights, locks doors, activates monitoring, adjusts climate
"Watch for the pizza" → monitors camera, notifies on delivery detection
"What's my 7-iron carry?" → queries golf simulator data
"I'm leaving"         → triggers departure workflow (away mode, security, energy saving)
```

## Philosophy

PICARD is not a smart home automation system or a collection of rules. It is a **home operating system** with intelligence, memory, and coordination — treating the entire house as a single responsive entity.
