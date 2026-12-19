from __future__ import annotations

from pymongo.database import Database


DEFAULT_ACTIVITIES = [
    {
        "slug": "campus-cleanliness",
        "activity_name": "Campus Cleanliness",
        "activity_type": "cleaning",
        "category": "cleanliness",
        "description": "Clean litter, dry waste, or cluttered areas across your campus grounds or shared indoor campus spaces and capture before-and-after GPS photos.",
        "instructions": [
            "Open the in-app GPS camera and capture a Before Activity photo of the littered or messy campus area.",
            "Wear gloves and collect all scattered litter, bottles, and wrappers into proper waste bags.",
            "Dispose of collected waste in designated campus bins.",
            "Stand at the same spot and capture the After Activity GPS photo showing the cleaned area.",
        ],
        "required_proof": "Before and After live GPS camera photographs captured at the same campus location showing clear cleanliness improvement.",
        "points": 75,
        "difficulty": "Medium",
        "image_url": "/images/activities/campus-cleanliness.png",
        "requires_before_after": True,
        "minimum_ai_score": 60,
        "is_primary": True,
        "is_active": True,
        "display_order": 1,
    },
    {
        "slug": "waste-segregation",
        "activity_name": "Waste Segregation",
        "activity_type": "cleaning",
        "category": "waste",
        "description": "Sort mixed campus waste into biodegradable and recyclable bins, documenting before-and-after organization.",
        "instructions": [
            "Capture a Before Activity GPS photo of unsorted waste or overflowing mixed waste.",
            "Separate wet organic waste, clean plastics, paper, and metals into labeled segregation bins.",
            "Ensure the area around the bins is tidy.",
            "Capture an After Activity GPS photo clearly showing the sorted bins and clean surroundings.",
        ],
        "required_proof": "Before and After live GPS camera photographs showing waste sorted cleanly into separate biodegradable and recyclable bins.",
        "points": 50,
        "difficulty": "Easy",
        "image_url": "/images/activities/waste-segregation.png",
        "requires_before_after": True,
        "minimum_ai_score": 60,
        "is_primary": False,
        "is_active": True,
        "display_order": 2,
    },
    {
        "slug": "plastic-collection",
        "activity_name": "Plastic Collection",
        "activity_type": "cleaning",
        "category": "recycling",
        "description": "Collect discarded single-use plastic bottles and wrappers from campus surroundings and prepare them for recycling.",
        "instructions": [
            "Capture a Before Activity GPS photo of the campus area with scattered plastic litter.",
            "Gather discarded plastic bottles and containers safely into a collection bag or crate.",
            "Deliver the collected plastic to a campus recycling point.",
            "Capture an After Activity GPS photo at the same spot showing the cleared ground or collected plastic batch.",
        ],
        "required_proof": "Before and After live GPS camera photographs showing removal of plastic waste from the campus spot.",
        "points": 50,
        "difficulty": "Easy",
        "image_url": "/images/activities/plastic-collection.png",
        "requires_before_after": True,
        "minimum_ai_score": 60,
        "is_primary": False,
        "is_active": True,
        "display_order": 3,
    },
    {
        "slug": "tree-plantation",
        "activity_name": "Tree Plantation",
        "activity_type": "plantation",
        "category": "tree",
        "description": "Plant a new native sapling or young tree on your campus grounds using before-and-after GPS camera documentation.",
        "instructions": [
            "Capture a Before Activity GPS photo of the prepared planting spot on your campus.",
            "Dig a suitable pit, place the native sapling upright, refill with soil, and water thoroughly.",
            "Capture an After Activity GPS photo showing the newly planted sapling firmly set in soil.",
        ],
        "required_proof": "Before and After live GPS camera photographs showing the planting spot and the newly planted sapling in soil.",
        "points": 100,
        "difficulty": "Medium",
        "image_url": "/images/activities/tree-plantation.png",
        "requires_before_after": True,
        "minimum_ai_score": 60,
        "is_primary": False,
        "is_active": True,
        "display_order": 4,
    },
    {
        "slug": "water-conservation",
        "activity_name": "Water Conservation",
        "activity_type": "water",
        "category": "water",
        "description": "Implement a campus water-saving action such as fixing a dripping tap, setting up rainwater collection, or plant drip watering.",
        "instructions": [
            "Capture a Before Activity GPS photo of the water fixture, garden bed, or conservation point.",
            "Complete the water-saving installation or maintenance.",
            "Capture an After Activity GPS photo showing the active conservation setup.",
        ],
        "required_proof": "Before and After live GPS camera photographs showing the water conservation setup or repaired fixture.",
        "points": 50,
        "difficulty": "Easy",
        "image_url": "/images/activities/water-conservation.png",
        "requires_before_after": True,
        "minimum_ai_score": 60,
        "is_primary": False,
        "is_active": True,
        "display_order": 5,
    },
    {
        "slug": "composting",
        "activity_name": "Composting",
        "activity_type": "composting",
        "category": "composting",
        "description": "Prepare or maintain a campus compost pit or bin by layering dry garden leaves with organic biodegradable scraps.",
        "instructions": [
            "Capture a Before Activity GPS photo of the organic scraps or compost pit.",
            "Layer green biodegradable scraps with dry leaves and aerate the compost.",
            "Capture an After Activity GPS photo showing the maintained compost setup.",
        ],
        "required_proof": "Before and After live GPS camera photographs of the compost pit or bin being layered and maintained.",
        "points": 75,
        "difficulty": "Medium",
        "image_url": "/images/activities/composting.png",
        "requires_before_after": True,
        "minimum_ai_score": 60,
        "is_primary": False,
        "is_active": True,
        "display_order": 6,
    },
    {
        "slug": "plant-care",
        "activity_name": "Plant Care",
        "activity_type": "plantation",
        "category": "tree",
        "description": "Water, weed, and mulch existing campus saplings or nursery beds to support healthy growth.",
        "instructions": [
            "Capture a Before Activity GPS photo of the campus saplings or garden bed needing care.",
            "Remove weeds, loosen topsoil gently, mulch, and water the plants.",
            "Capture an After Activity GPS photo showing the watered and tended plants.",
        ],
        "required_proof": "Before and After live GPS camera photographs showing the plants before and after watering/tending.",
        "points": 30,
        "difficulty": "Easy",
        "image_url": "/images/activities/plant-care.png",
        "requires_before_after": True,
        "minimum_ai_score": 60,
        "is_primary": False,
        "is_active": True,
        "display_order": 7,
    },
    {
        "slug": "environmental-awareness",
        "activity_name": "Environmental Awareness",
        "activity_type": "awareness",
        "category": "awareness",
        "description": "Organize or lead a campus eco-club awareness display, poster campaign, or student sustainability session.",
        "instructions": [
            "Capture a Before Activity GPS photo of the setup or preparation area.",
            "Display your environmental awareness posters or conduct the campus session.",
            "Capture an After Activity GPS photo showing the active display or student awareness session.",
        ],
        "required_proof": "Before and After live GPS camera photographs showing your environmental awareness display or campus outreach.",
        "points": 60,
        "difficulty": "Medium",
        "image_url": "/images/activities/environmental-awareness.png",
        "requires_before_after": True,
        "minimum_ai_score": 60,
        "is_primary": False,
        "is_active": True,
        "display_order": 8,
    },
]


LEGACY_BADGE_SLUGS = [
    "green-beginner",
    "nature-explorer",
    "tree-guardian",
    "eco-champion",
    "planet-protector",
]

STREAK_BADGES = [
    {
        "slug": "daily-sprout",
        "badge_name": "DAILY SPROUT",
        "description": "Complete all required eco-activities and daily quiz tasks for 1 qualifying day.",
        "points_requirement": None,
        "activity_requirement": None,
        "category_requirement": "streak",
        "streak_requirement": 1,
        "monthly_requirement": False,
        "achievement_type": "daily_sprout",
        "image_url": "/images/badges/daily-sprout.png",
        "display_order": 1,
    },
    {
        "slug": "7-day-streak",
        "badge_name": "7 DAY STREAK",
        "description": "Complete all required daily tasks for 7 consecutive calendar days.",
        "points_requirement": None,
        "activity_requirement": None,
        "category_requirement": "streak",
        "streak_requirement": 7,
        "monthly_requirement": False,
        "achievement_type": "streak_7",
        "image_url": "/images/badges/7-day-streak.png",
        "display_order": 2,
    },
    {
        "slug": "30-day-rooted",
        "badge_name": "30 DAY ROOTED",
        "description": "Complete all required daily tasks for 30 consecutive calendar days.",
        "points_requirement": None,
        "activity_requirement": None,
        "category_requirement": "streak",
        "streak_requirement": 30,
        "monthly_requirement": False,
        "achievement_type": "streak_30",
        "image_url": "/images/badges/30-day-rooted.png",
        "display_order": 3,
    },
    {
        "slug": "monthly-champion",
        "badge_name": "MONTHLY CHAMPION",
        "description": "Complete all required tasks for every required day in a calendar month.",
        "points_requirement": None,
        "activity_requirement": None,
        "category_requirement": "monthly",
        "streak_requirement": None,
        "monthly_requirement": True,
        "achievement_type": "monthly_champion",
        "image_url": "/images/badges/monthly-champion.png",
        "display_order": 4,
    },
]

DEFAULT_BADGES = STREAK_BADGES


def seed_reference_data(db: Database) -> None:
    """Upsert the 8 core eco activities and strictly the 4 uploaded achievement badges."""
    for activity in DEFAULT_ACTIVITIES:
        db.activities.update_one(
            {"slug": activity["slug"]},
            {"$set": activity},
            upsert=True,
        )

    legacy_ids = [
        doc["_id"]
        for doc in db.badges.find({"slug": {"$in": LEGACY_BADGE_SLUGS}}, {"_id": 1})
    ]
    if legacy_ids:
        db.student_badges.delete_many({"badge_id": {"$in": legacy_ids}})
        db.badges.delete_many({"_id": {"$in": legacy_ids}})

    for s_badge in STREAK_BADGES:
        db.badges.update_one(
            {"slug": s_badge["slug"]},
            {"$set": s_badge},
            upsert=True,
        )
