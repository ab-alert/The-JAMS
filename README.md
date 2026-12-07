# The ESCAPE — The JAMS

> **When reality collapses, would you risk everything for a world whose rules you do not understand?**

## Project Overview

**The ESCAPE** is a first-person interactive digital-world experience built using **OpenUSD, NVIDIA Omniverse, Python, PhysX, TouchDesigner, and other 3D tools**.

The player experiences the world through a first-person camera.

The experience moves through:

**Seattle → Disaster → Portal → After World**

The goal is not simply to create separate scenes. Each team member develops part of the experience independently, while **OpenUSD and `main.usda` compose those parts into one shared world.**

---

# Team Responsibilities

| Team Member | Main Responsibility | Primary Files |
| --- | --- | --- |
| **Jiayue** | Seattle / First World | `layers/seattle_city_jiayue.usda` |
| **Avi** | Seattle disaster + gameplay/integration | `layers/seattle_disaster_avi.usda`, `layers/integration_avi.usda` |
| **Si** | TouchDesigner portal + After World | `layers/touchdesigner_si.usda`, `layers/afterworld_si.usda`, `touchdesigner/` |
| **Melissa** | Asset research, requirements and production planning | `asset_planning/` |

---

# OpenUSD Architecture

The master stage is:

`main.usda`

It references the team's independently authored USD files.

```text
main.usda
│
├── SeattleCity
│   └── ./layers/seattle_city_jiayue.usda
│
├── SeattleDisaster
│   └── ./layers/seattle_disaster_avi.usda
│
├── Portal
│   └── ./layers/touchdesigner_si.usda
│
├── AfterWorld
│   └── ./layers/afterworld_si.usda
│
└── Gameplay
    └── ./layers/integration_avi.usda
```

The references use **relative paths**, so the project works even when team members clone the repository into different locations on their computers.

---

# Repository Structure

```text
The-JAMS/
│
├── main.usda
│
├── layers/
│   ├── seattle_city_jiayue.usda
│   ├── seattle_disaster_avi.usda
│   ├── touchdesigner_si.usda
│   ├── afterworld_si.usda
│   └── integration_avi.usda
│
├── assets/
├── asset_planning/
│   ├── references/
│   └── sources/
│
├── touchdesigner/
│   ├── project/
│   ├── shaders/
│   └── exports/
│
├── scripts/
├── data/
│
└── docs/
    ├── diagrams/
    ├── progress/
    └── screenshots/
```

---

# Important Collaboration Rule

## Do not edit another person's USD file.

Jiayue works in:

`layers/seattle_city_jiayue.usda`

Avi works in:

`layers/seattle_disaster_avi.usda`

and:

`layers/integration_avi.usda`

Si works in:

`layers/touchdesigner_si.usda`

and:

`layers/afterworld_si.usda`

Melissa works primarily in:

`asset_planning/`

This separation prevents Git conflicts and allows everyone to work independently.

---

# What Is `main.usda`?

`main.usda` is the **assembly stage**.

It should not normally be used as anyone's personal modeling or experimentation file.

It combines the team layers into the complete experience.

Use `main.usda` when you want to:

- see the complete project;
- test integration;
- check another member's latest work;
- test the transition between worlds;
- test the final first-person experience.

Use your **own layer** when creating or modifying your contribution.

---

# New Computer Setup

Each team member needs two separate things:

```text
DSC/
│
├── kit-app-template/    ← NVIDIA Omniverse application
│
└── The-JAMS/            ← our project
```

**Do not put `kit-app-template` inside `The-JAMS`.**

The Kit App Template is the application used to run USD Composer.

The-JAMS contains the actual project files shared through GitHub.

---

# 1. Clone The-JAMS

Choose a folder where you want to keep the project.

Example:

```powershell
cd "C:\Users\YOUR_USERNAME\DSC"
```

Clone the repository:

```powershell
git clone https://github.com/ab-alert/The-JAMS.git
```

Enter the repository:

```powershell
cd The-JAMS
```

Check it:

```powershell
git status
```

You should normally see:

```text
On branch main
Your branch is up to date with 'origin/main'.

nothing to commit, working tree clean
```

---

# 2. Git LFS Setup

Check Git LFS:

```powershell
git lfs version
```

Then initialize it:

```powershell
git lfs install
```

The repository's `.gitattributes` already specifies which large asset types should use Git LFS.

---

# 3. Install / Create USD Composer

The NVIDIA Kit application is separate from The-JAMS.

Go to the folder where you keep development tools:

```powershell
cd "C:\Users\YOUR_USERNAME\DSC"
```

Clone NVIDIA Kit App Template:

```powershell
git clone https://github.com/NVIDIA-Omniverse/kit-app-template.git
```

Enter it:

```powershell
cd kit-app-template
```

Create the Kit applications:

```powershell
.\repo.bat template new
```

Choose:

**Application → USD Composer**

After the template is generated, build:

```powershell
.\repo.bat build
```

Then launch:

```powershell
.\repo.bat launch
```

Choose:

```text
my_company.my_usd_composer.kit
```

The exact generated application name may vary if you chose a different company/application name during setup.

---

# 4. Opening Your Work in Composer

After Composer launches, use:

**File → Open**

Navigate to your local clone of:

`The-JAMS`

## Jiayue

Open:

`The-JAMS/layers/seattle_city_jiayue.usda`

Jiayue should build and edit the **Seattle / First World environment** here.

---

## Si — Portal

Open:

`The-JAMS/layers/touchdesigner_si.usda`

This file represents the **Omniverse/OpenUSD side of the TouchDesigner portal**.

TouchDesigner source files should go into:

```text
touchdesigner/
├── project/
├── shaders/
└── exports/
```

For example:

- `.toe` → `touchdesigner/project/`
- GLSL → `touchdesigner/shaders/`
- exported textures/video → `touchdesigner/exports/`

---

## Si — After World

Open:

`The-JAMS/layers/afterworld_si.usda`

Build the **After World** here.

Do not build the After World directly inside `main.usda`.

---

## Avi — Seattle Disaster

Open:

`The-JAMS/layers/seattle_disaster_avi.usda`

This file contains disaster-related world content such as:

- damaged structures;
- debris;
- falling objects;
- disaster props;
- population elements;
- disaster effects.

---

## Avi — Gameplay / Integration

Open:

`The-JAMS/layers/integration_avi.usda`

This layer is for experience/runtime elements such as:

- first-person player;
- Character Controller;
- cameras;
- spawn points;
- triggers;
- Action Graphs;
- runtime interaction.

Python source code should normally be stored in:

`scripts/`

---

# 5. Viewing the Complete Project

To see everyone's work together, open:

`The-JAMS/main.usda`

You should see the referenced contributions under:

```text
/World
├── SeattleCity
├── SeattleDisaster
├── Portal
├── AfterWorld
└── Gameplay
```

If another person's latest work does not appear, first make sure you have pulled their newest Git commits.

---

# Daily Git Workflow

## Before You Start Working

Go to your local The-JAMS repository:

```powershell
cd "PATH_TO_YOUR_LOCAL\The-JAMS"
```

Always pull first:

```powershell
git pull
```

Then check:

```powershell
git status
```

You want a clean working tree before beginning.

---

# Work in Composer

Open **your own `.usda` file**.

Make your changes.

Save with:

**Ctrl + S**

Then return to the terminal.

---

# Check What Changed

Run:

```powershell
git status
```

Read the output before staging anything.

Make sure the files shown are files you intentionally changed.

---

# Stage Your Work

Stage only your files whenever possible.

### Jiayue example

```powershell
git add layers/seattle_city_jiayue.usda
```

### Si portal example

```powershell
git add layers/touchdesigner_si.usda
```

### Si After World example

```powershell
git add layers/afterworld_si.usda
```

### Avi disaster example

```powershell
git add layers/seattle_disaster_avi.usda
```

### Avi gameplay example

```powershell
git add layers/integration_avi.usda
```

Avoid blindly using:

```text
git add .
```

unless you have checked every changed file.

---

# Commit Your Work

Use a descriptive commit message.

Examples:

```powershell
git commit -m "Add Seattle street blockout"
```

```powershell
git commit -m "Update TouchDesigner portal material"
```

```powershell
git commit -m "Add After World environment"
```

```powershell
git commit -m "Add disaster debris test"
```

---

# Pull Again Before Pushing

Because other teammates may have pushed while you were working, run:

```powershell
git pull --rebase
```

If there are no conflicts, continue.

If Git reports a conflict, **do not randomly choose a version or delete files**. Stop and coordinate with the person who owns the conflicting file.

---

# Push to GitHub

Run:

```powershell
git push
```

Then verify:

```powershell
git status
```

You ideally want:

```text
On branch main
Your branch is up to date with 'origin/main'.

nothing to commit, working tree clean
```

---

# When Someone Else Pushes New Work

You do not need to clone the repository again.

Simply go to your existing repository:

```powershell
cd "PATH_TO_YOUR_LOCAL\The-JAMS"
```

and run:

```powershell
git pull
```

Then reopen or reload `main.usda` in Composer to see the updated composition.

---

# Melissa — Asset Planning Workflow

Melissa's work is organized under:

`asset_planning/`

The purpose is to identify what the team needs before everyone independently searches for assets.

Recommended organization:

```text
asset_planning/
├── asset_list.md
├── references/
└── sources/
```

The asset list should identify needs for:

### Seattle

- buildings;
- streets;
- Seattle landmarks;
- storefronts;
- streetlights;
- traffic lights;
- vehicles;
- signs;
- vegetation;
- street props.

### Disaster

- concrete debris;
- broken facade pieces;
- damaged vehicles;
- broken glass;
- smoke;
- dust;
- fire;
- destruction effects.

### Population

- civilian characters;
- running animations;
- evacuation animations;
- crowd assets.

### Portal

- portal textures;
- shader requirements;
- portal geometry;
- audio;
- transition effects.

### After World

- architecture;
- environmental props;
- atmospheric assets;
- floating/reversed-gravity elements;
- lighting references;
- effects.

Melissa can commit planning updates using the same Git workflow:

```powershell
git pull
git status
git add asset_planning
git commit -m "Update project asset requirements"
git pull --rebase
git push
```

---

# Project Runtime Architecture

The experience is being designed as a **first-person interactive world**, not simply as a rendered movie.

Conceptually:

```text
FIRST-PERSON PLAYER
        ↓
SEATTLE
        ↓
DISASTER ESCALATES
        ↓
CIVILIANS / ENVIRONMENT REACT
        ↓
PLAYER NAVIGATES THROUGH DISASTER
        ↓
PORTAL
        ↓
PLAYER CHOOSES TO ENTER
        ↓
AFTER WORLD
```

Our technical experiments have already tested:

- PhysX colliders;
- rigid bodies;
- gravity;
- Character Controller;
- WASD navigation;
- first-person movement;
- trigger volumes;
- Action Graph;
- OpenUSD references;
- runtime world-state switching.

---

# Tool Responsibilities

```text
OpenUSD
→ scene structure and composition

NVIDIA Omniverse / Kit
→ interactive runtime and rendering

PhysX
→ collision and physical simulation

Action Graph
→ event-driven behavior

Python
→ higher-level experience logic

TouchDesigner
→ portal visual system

GitHub
→ collaboration and version control
```

---

# Team Rules

1. **Always `git pull` before starting work.**
2. Work primarily in **your assigned file**.
3. Do not edit another member's USD file without coordinating first.
4. Do not use `main.usda` as a personal modeling file.
5. Save all project assets inside `The-JAMS`.
6. Use the correct repository folder for each asset.
7. Run `git status` before staging.
8. Stage only intentional changes.
9. Use descriptive commit messages.
10. Run `git pull --rebase` before pushing.
11. Never force-push to `main`.
12. Do not resolve another member's USD conflict by guessing.
13. Push working changes so the team can pull them.
14. Keep temporary tests out of the production layers unless they are intentionally part of the project.

---

# Core Pipeline

```text
DESIGN / CONTENT TOOLS
        ↓
      OpenUSD
        ↓
   main.usda
        ↓
NVIDIA OMNIVERSE
        ↓
PHYSICS + INTERACTION
        ↓
    THE ESCAPE
```

The goal is for each person to work independently while OpenUSD allows those contributions to become one coherent interactive world.