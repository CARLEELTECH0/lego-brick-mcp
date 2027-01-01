# 2026–2027 FLL BIOGLOW™ Digital Solution Pack (Zachary Trautwein SPIKE Prime Robot)

Complete Scratch Word Blocks (`.llsp3`) mission suite + **100% SPIKE Prime Base + Expansion Kit attachment build plans** for solving all 15 **FLL BIOGLOW (Founders Edition)** missions (up to **520–530 points**).

---

## 1. Robot Setup & Port Mapping (Zachary Trautwein SPIKE Prime Build)

| Hub Port | Component | Notes |
|---|---|---|
| **A** | Left Drive Motor (Small/Medium Angular Motor) | 56 mm small wheel (`1 rotation = 17.6 cm`) |
| **B** | Right Drive Motor (Small/Medium Angular Motor) | 56 mm small wheel |
| **C** | Front Attachment Motor (Large Angular Motor) | Used on Run 2 (M02/M08/M09) & optional Run 4 (M12 tie) |
| **D** | Back Attachment Motor (Large Angular Motor) | Spare / optional back hook |
| **E** | Left Color Sensor | For line squaring / black-line alignment |
| **F** | Right Color Sensor | For line squaring |
| **Built-in** | 6-Axis Hub Gyro (Yaw) | Reset at start of every run |

> **Tip:** If your drive motors are plugged into different ports (e.g. `C+D`), just change the single `set movement motors to A+B` block at the top of each `.llsp3` file in SPIKE App 3!

---

## 2. Optimal Dock Strategy (M13, M14, M15)

Before the match starts, you choose which of the 3 Docks holds M13, M14, and M15:

| Dock | Place This Mission | Why This Wins |
|---|---|---|
| **Farm Dock** *(near M10 Spider Habitat)* | **M13 — Keystone Species** (30 pts) | Simple straight-in drop of your heavy Bag-20 block — zero twisting near the fragile Spider Habitat (+20 free pts for M10!). |
| **Mine Dock** *(near Right/Blue Home, 2 walls)* | **M15 — Biocentric Architecture** (40 pts) | Align cleanly on the two walls; inclined passive ramp raises Nesting Canopy for the **Mine Dock Environmental Bonus (+10)**! |
| **City Dock** | **M14 — Seeds of Renewal** (40 pts) | Drop all 4 collected seeds from a tall bottom-opening passive basket; wiggle 3× so all 4 touch the mat (`4 × 10 = 40 pts`). No "No Equipment Constraint" — basket can even stay behind! |

---

## 3. Quick-Swap Attachment Master Mount (Build This First!)

To switch attachments in **under 3 seconds** in Home without removing pins from your robot:
1. On the front purple `9×7` frame of your Zachary Trautwein robot, leave **two open vertical pin holes** (spaced 7–9 studs apart) facing **upward**, plus **two frictionless tan/blue axle-pins** sticking forward.
2. Every passive attachment simply **slides straight down** onto those 2 guide pins like a forklift sleeve (zero snapping!).
3. For Run 2 (active lift arm), slide an open-ended **3-stud Technic gear/beam coupler** straight onto Port C's axle!

---

## 4. The 5 Mission Runs & Attachment Blueprints

### Slot 0 — `00_calibration_gyro.llsp3` (Do This First!)
- Drives `30 cm` forward (measure with a ruler; if it travels 28–32 cm, verify `set 1 motor rotation to 17.6 cm moved` in SPIKE App 3), tests a 90° right turn, and cycles Front Motor C (`+90° / -90°`).

### Slot 1 — `01_run1_left_M03_M05_M01.llsp3` | Left Launch | **70–80 pts** | **100% Passive**
- **Missions:** **M03 Flip the Rock** (20–30 pts) → **M05 Reaching Roots** (20 pts) → **M01 Drone Survey** (20–30 pts).
- **Attachment A ("Flat Pusher + Flag Poker"):**
  - Parts (all from Base + Expansion): 1× `15L` flat front bumper beam, 2× `7L` side arms, 1× `5L` axle sticking straight forward at Research Flag height (M03), 1× angled `9L` right-side sweeper beam (M05).
  - How it works: Drive forward so the `5L` protruding axle pokes the M03 Research Flag down; back up & pivot right so the `9L` side sweeper flicks M05 Reaching Roots completely out; square on left wall & push M01 red Scan Marker straight forward to lift the Drone (and flip the LiDAR map!).

### Slot 2 — `02_run2_left_M02_M08_M09.llsp3` | Left Launch | **90 pts + 4 Seeds** | **1 Motor (Port C)**
- **Missions:** **M02 Exploding Seeds** (30 pts, 3 seeds) → **M08 Tangled** (30 pts) → **M09 Research Platform** (30 pts, +1 seed).
- **Attachment B ("Dual-Beam Lift Fork + Catch Basket"):**
  - Parts: Open U-shaped `11L × 7L` low catch-fence attached passively to the front bumper (wider than the Seed rings so released seeds roll straight in!), PLUS a strong **dual-beam parallel fork** (`2× 11L` beams braced with a `5L` crossbar) mounted directly on **Port C Large Motor**.
  - How it works: Drive to M02 stalk & lower fork to knock all 3 seeds into the catch basket; drive to M08 tree, lift vine off hook and swing right (toward Blue Home so it won't block M09!); slide dual-beam fork under both sides of M09 Research Platform close to the tree and lift **140°** to raise platform + deploy Camera Trap + drop the 4th Seed into your basket!

### Slot 3 — `03_run3_left_M04_M06_M07.llsp3` | Left Launch | **90–100 pts** | **100% Passive**
- **Missions:** **M04 Lucky Leaves** (30 pts) → **M06 Leafcutter Frenzy** (40 pts) → **M07 Humongous Fungus** (20–30 pts).
- **Attachment C ("Adjustable 2-Prong Leaf Fork + Slow Ant Hood + Side Hook"):**
  - Parts: Front `11L` horizontal bar with **3 marked pin slots** (Left / Middle / Right) and **2 removable `5L` axle forks** — when the referee reveals where the katydid is, snap the 2 forks into the **other 2 slots** in 2 seconds! Above/behind it, mount a flat `9×7` frame roof hood (prevents M06 leaf fragments from bouncing out when pushing at 20% speed) + a left-side `7L` L-hook to pull M07's lever.

### Slot 4 — `04_run4_right_M12_M11_M13.llsp3` | Right Launch | **80 pts** | **Passive + Optional Port C Hook**
- **Missions:** **M12 Forest Elder** (20–30 pts) → **M11 Window to the Past** (20 pts) → **M13 Keystone Species at Farm Dock** (30 pts) — while staying clear of **M10 Fragile Microhabitats** (+20 free pts!).
- **Attachment D ("Wedge Ramp + Root Pull Latch + Trapdoor Keystone Box"):**
  - Parts: Low `45°` sloped Technic wedge on the right front (slides under M12 Cane and raises it against the tree); flexible hinged pull-latch on the front-left (clicks over the top of M11 Root Cover when driving in, then pulls it flat to the mat when reversing!); compact open-bottom box holding your **dense, heavy Bag-20 Keystone Species block** with a front bump-trigger axle that drops it squarely onto the Farm Dock Restoration Platform.

### Slot 5 — `05_run5_right_M15_M14.llsp3` | Right Launch | **80 pts** | **100% Passive**
- **Missions:** **M15 Biocentric Architecture at Mine Dock** (40 pts) → **M14 Seeds of Renewal at City Dock** (40 pts).
- **Attachment E ("3-in-1 Architecture Frame + Tall Seed Dropper"):**
  - Parts: Inclined `11L` ramp beam (raises M15 Nesting Canopy on approach for Mine Bonus), low Technic curved tooth (`1×3` tooth on axle) to press/pull Compost Hatch open, backward-facing L-hook to slide Garden Skylight in on reverse, and a **tall bottom-opening basket** holding your 4 collected Seeds that opens on contact with the City Dock Replantation Station while the robot wiggles `±3 cm` three times so all 4 seeds touch the mat!

---

## 5. Real-Table Calibration Rule (How to Tune in 10 Minutes)

1. Open `programs/00_calibration_gyro.llsp3` in **LEGO Education SPIKE App 3**, download to **Slot 0**, and run it.
2. Put a piece of painter's tape on the Launch Area corner (or build a simple 2-beam LEGO Launch Jig!) so you start in the **exact same millimeter** every single run.
3. For each Run (`01` through `05`), adjust ONLY the **named distance variables at the top** (`dist_to_m03_cm`, `dist_to_m01_cm`, etc.) by ±2–5 cm until each mission hits **at least 8 out of 10 times** before moving to the next run!
