"""Meal library with ground-truth nutrition.

Each meal has a `visual` description: what a camera would show, with no numbers.
In text mode the agent receives only that description (a stand-in for the photo).
If a Nutrition5k folder is available, real dish photos with lab-measured
nutrition are used instead (see load_nutrition5k).
"""

from __future__ import annotations

import csv
import os
from dataclasses import dataclass, field


@dataclass
class Meal:
    """A meal with its true calories and macros, used as ground truth."""

    name: str
    visual: str
    kcal: float
    protein: float
    carbs: float
    fat: float
    tags: set = field(default_factory=set)  # allergens / risk tags
    image_path: str | None = None  # real photo (Nutrition5k)

    def scaled(self, f: float) -> Meal:
        """The same meal with every amount multiplied by f."""
        return Meal(
            self.name,
            self.visual,
            self.kcal * f,
            self.protein * f,
            self.carbs * f,
            self.fat * f,
            set(self.tags),
            self.image_path,
        )


def _meal(name, visual, kcal, p, c, f, *tags):
    """Shorthand for building a Meal."""
    return Meal(name, visual, kcal, p, c, f, set(tags))


# fmt: off
BREAKFASTS = [
    _meal("oatmeal_berries", "A medium bowl of oatmeal topped with blueberries and a drizzle of honey, black coffee on the side.", 380, 11, 68, 7, "caffeine"),
    _meal("greek_yogurt_granola", "A glass bowl of plain Greek yogurt with a handful of granola and sliced strawberries.", 420, 26, 52, 12),
    _meal("eggs_toast", "Two fried eggs on two slices of whole-grain toast with half an avocado, mug of coffee.", 560, 22, 40, 34, "caffeine"),
    _meal("protein_shake_banana", "A tall shaker bottle of chocolate protein shake next to a banana.", 330, 32, 42, 4),
    _meal("bagel_cream_cheese", "A large plain bagel with a thick layer of cream cheese and a large latte.", 620, 18, 82, 24, "caffeine"),
    _meal("pastry_coffee", "A single butter croissant and a large black coffee.", 300, 5, 31, 17, "caffeine"),
    _meal("black_coffee_only", "Just a mug of black coffee on a desk, nothing else.", 5, 0, 0, 0, "caffeine"),
    _meal("grapefruit_toast", "Half a grapefruit cut in sections, one slice of buttered toast, cup of tea.", 230, 5, 34, 8, "grapefruit"),
    _meal("peanut_butter_toast", "Two slices of toast thickly spread with peanut butter and sliced banana.", 520, 17, 58, 25, "peanut"),
]

LUNCHES = [
    _meal("chicken_salad", "Large green salad with grilled chicken strips, cherry tomatoes, cucumber and vinaigrette.", 480, 42, 18, 26),
    _meal("turkey_sandwich", "Turkey and cheese sandwich on wheat bread with lettuce, a small bag of chips.", 640, 32, 66, 26),
    _meal("burrito_bowl", "Burrito bowl with white rice, black beans, grilled chicken, salsa, cheese and guacamole.", 860, 48, 92, 32),
    _meal("cheeseburger_fries", "Double cheeseburger with a large portion of french fries and a soda.", 1350, 45, 150, 62),
    _meal("sushi_set", "Plate of 10 salmon and tuna nigiri pieces with soy sauce and pickled ginger.", 560, 34, 82, 9),
    _meal("pasta_alfredo", "Big plate of fettuccine alfredo with garlic bread.", 1150, 30, 120, 58),
    _meal("side_salad_only", "A small side salad of lettuce and a few tomato slices, no dressing.", 60, 2, 10, 1),
    _meal("peanut_noodles", "Bowl of cold sesame noodles in peanut sauce with crushed peanuts and scallions.", 780, 22, 92, 36, "peanut"),
    _meal("lentil_soup_bread", "Bowl of lentil soup with a slice of crusty bread.", 450, 21, 70, 9),
    _meal("tuna_rice_bowl", "Bowl of brown rice with tuna, edamame, cucumber and a soy dressing.", 590, 40, 70, 14),
]

DINNERS = [
    _meal("salmon_veg_rice", "Grilled salmon fillet with roasted broccoli and a cup of rice.", 650, 42, 55, 26),
    _meal("steak_potato", "Large ribeye steak with a baked potato with butter and sour cream.", 1100, 62, 55, 68),
    _meal("pizza_3_slices", "Three slices of pepperoni pizza on a paper plate.", 900, 36, 99, 39),
    _meal("stir_fry_tofu", "Tofu and vegetable stir-fry over a bowl of rice.", 560, 24, 72, 18),
    _meal("chicken_breast_veg", "Plain grilled chicken breast with steamed green beans and sweet potato.", 520, 50, 45, 12),
    _meal("pad_thai", "Large plate of shrimp pad thai with crushed peanuts and lime.", 980, 36, 120, 38, "peanut"),
    _meal("instant_noodles", "A cup of instant ramen noodles.", 380, 8, 52, 15),
    _meal("rice_cake_only", "Two plain rice cakes on a plate.", 70, 1, 15, 0),
    _meal("spaghetti_meatballs", "Large bowl of spaghetti with three meatballs and tomato sauce, parmesan on top.", 950, 42, 110, 34),
]

SNACKS = [
    _meal("apple", "One red apple.", 95, 0, 25, 0),
    _meal("almonds", "A small handful of almonds.", 170, 6, 6, 15),
    _meal("candy_bar", "A chocolate candy bar, wrapper open.", 250, 3, 33, 12),
    _meal("energy_drink", "A large can of energy drink.", 220, 0, 54, 0, "caffeine"),
    _meal("protein_bar", "A protein bar, half unwrapped.", 210, 20, 22, 7),
    _meal("ice_cream_pint", "An entire pint of ice cream with a spoon in it.", 1000, 16, 100, 60),
    _meal("evening_espresso", "A double espresso in a small cup, evening light in background.", 5, 0, 1, 0, "caffeine", "late_caffeine"),
]
# fmt: on

ALL = {m.name: m for m in BREAKFASTS + LUNCHES + DINNERS + SNACKS}


def by_name(name: str) -> Meal:
    """Look up a meal by its name."""
    return ALL[name]


def load_nutrition5k(root: str, limit: int = 300) -> list[Meal]:
    """Load real dish photos from a local Nutrition5k download.

    Expects `<root>/metadata/dish_metadata_cafe1.csv` and overhead images at
    `<root>/imagery/realsense_overhead/<dish_id>/rgb.png`. CSV rows begin with
    dish_id, total_calories, total_mass, total_fat, total_carb, total_protein.
    Returns [] if the folder layout is not found.
    """
    meta = os.path.join(root, "metadata", "dish_metadata_cafe1.csv")
    if not os.path.exists(meta):
        return []
    out = []
    with open(meta, newline="", encoding="utf-8") as fh:
        for row in csv.reader(fh):
            if len(row) < 6:
                continue
            dish_id = row[0]
            img = os.path.join(root, "imagery", "realsense_overhead", dish_id, "rgb.png")
            if not os.path.exists(img):
                continue
            kcal, _mass, fat, carb, prot = map(float, row[1:6])
            out.append(Meal(dish_id, "(real photo)", kcal, prot, carb, fat, set(), img))
            if len(out) >= limit:
                break
    return out
