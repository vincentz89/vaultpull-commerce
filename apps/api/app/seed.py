import asyncio
from decimal import Decimal
from sqlalchemy import select

from app.db import AsyncSessionLocal, Base, engine
from app.models import ProductTemplate, ProductVariant

# White-label collectibles catalog covering Blind Boxes, Figures, Plushies, B2G1, Pre-Order, and B2B sets
SEED_CATALOG = [
    {
        "erp_template_id": 1001,
        "slug": "cyber-chibi-squad-blind-box-vol-1",
        "name": "Cyber Chibi Squad Blind Box Vol. 1",
        "category_slug": "blindboxes",
        "franchise": "Neon Strikers",
        "description": "Official mystery mini-figure series featuring 6 regular designs and 1 secret chase figure.",
        "condition_note": "Outer display box may show minor transit creases. Sealed foil inside is guaranteed mint.",
        "image_url": "https://placehold.co/600x600/292C6A/FFFFFF?text=Cyber+Chibi+Box",
        "promo_tags": ["b2g1", "new"],
        "variants": [
            {
                "erp_product_id": 2001,
                "sku": "VP-CCS-SEALED",
                "barcode": "4806500100011",
                "variant_label": "Sealed Blind Box (1 Random)",
                "uom_pack_size": 1,
                "price_php": Decimal("480.00"),
                "b2b_price_php": Decimal("360.00"),
                "b2b_moq": 6,
                "free_qty": 24,
                "allow_preorder": False,
                "effective_ribbon": "new",
                "eta_label": None,
            },
            {
                "erp_product_id": 2002,
                "sku": "VP-CCS-KAIRO",
                "barcode": "4806500100028",
                "variant_label": "Confirmed Pull — Kairo",
                "uom_pack_size": 1,
                "price_php": Decimal("590.00"),
                "b2b_price_php": None,
                "b2b_moq": 1,
                "free_qty": 2,
                "allow_preorder": False,
                "effective_ribbon": "new",
                "eta_label": None,
            },
            {
                "erp_product_id": 2003,
                "sku": "VP-CCS-FULLSET",
                "barcode": "4806500100035",
                "variant_label": "Full Display Set (6 Boxes)",
                "uom_pack_size": 6,
                "price_php": Decimal("2799.00"),
                "b2b_price_php": Decimal("2150.00"),
                "b2b_moq": 2,
                "free_qty": 4,
                "allow_preorder": False,
                "effective_ribbon": "new",
                "eta_label": None,
            },
        ],
    },
    {
        "erp_template_id": 1002,
        "slug": "valkyrie-astra-1-7-scale-figure",
        "name": "[ApexCraft] Valkyrie Astra 1/7 Scale Figure - Starlight Ver.",
        "category_slug": "figures",
        "franchise": "Starbound Chronicles",
        "description": "Painted ABS/PVC 1/7 scale collectible statue with translucent starlight diorama base. Height: 255mm.",
        "condition_note": "Main box may have minor shipping dents. If box perfection is required, please message before ordering.",
        "image_url": "https://placehold.co/600x600/A433E1/FFFFFF?text=Valkyrie+1%2F7+Scale",
        "promo_tags": ["preorder"],
        "variants": [
            {
                "erp_product_id": 2004,
                "sku": "VP-VALK-STD",
                "barcode": "4806500200018",
                "variant_label": "Standard Edition",
                "uom_pack_size": 1,
                "price_php": Decimal("5699.00"),
                "b2b_price_php": Decimal("4650.00"),
                "b2b_moq": 2,
                "free_qty": 0,
                "allow_preorder": True,
                "effective_ribbon": "preorder",
                "eta_label": "ETA: May – June 2027",
            },
            {
                "erp_product_id": 2005,
                "sku": "VP-VALK-DLX",
                "barcode": "4806500200025",
                "variant_label": "Deluxe Edition (+ Acrylic Bonus)",
                "uom_pack_size": 1,
                "price_php": Decimal("6499.00"),
                "b2b_price_php": Decimal("5299.00"),
                "b2b_moq": 2,
                "free_qty": 0,
                "allow_preorder": True,
                "effective_ribbon": "preorder",
                "eta_label": "ETA: May – June 2027",
            },
        ],
    },
    {
        "erp_template_id": 1003,
        "slug": "mofu-spirit-plush-sling-bag",
        "name": "Mofu Spirit Plush Sling Bag",
        "category_slug": "plushies",
        "franchise": "Pocket Spirits",
        "description": "Soft velboa plush sling bag with adjustable strap and zippered pouch. Grouped under one card to avoid feed flooding.",
        "condition_note": None,
        "image_url": "https://placehold.co/600x600/1E3A8A/FFFFFF?text=Mofu+Plush+Bag",
        "promo_tags": ["b2g1"],
        "variants": [
            {
                "erp_product_id": 2006,
                "sku": "VP-MOFU-SOLAR",
                "barcode": "4806500300015",
                "variant_label": "Solar Fox",
                "uom_pack_size": 1,
                "price_php": Decimal("1290.00"),
                "b2b_price_php": Decimal("950.00"),
                "b2b_moq": 4,
                "free_qty": 3,
                "allow_preorder": False,
                "effective_ribbon": None,
                "eta_label": None,
            },
            {
                "erp_product_id": 2007,
                "sku": "VP-MOFU-FROST",
                "barcode": "4806500300022",
                "variant_label": "Frost Cat",
                "uom_pack_size": 1,
                "price_php": Decimal("1290.00"),
                "b2b_price_php": Decimal("950.00"),
                "b2b_moq": 4,
                "free_qty": 1,
                "allow_preorder": False,
                "effective_ribbon": None,
                "eta_label": None,
            },
            {
                "erp_product_id": 2008,
                "sku": "VP-MOFU-STORM",
                "barcode": "4806500300039",
                "variant_label": "Storm Hound",
                "uom_pack_size": 1,
                "price_php": Decimal("1290.00"),
                "b2b_price_php": Decimal("950.00"),
                "b2b_moq": 4,
                "free_qty": 0,
                "allow_preorder": False,
                "effective_ribbon": "out_of_stock",
                "eta_label": None,
            },
        ],
    },
    {
        "erp_template_id": 1004,
        "slug": "acrylic-character-standee-festival",
        "name": "Starlight Festival Acrylic Standee",
        "category_slug": "standees",
        "franchise": "Starbound Chronicles",
        "description": "High-clarity double-sided 16cm acrylic standee with protective peel film.",
        "condition_note": "Peel off the protective matte film on both sides before displaying.",
        "image_url": "https://placehold.co/600x600/312E81/FFFFFF?text=Acrylic+Standee",
        "promo_tags": ["b2g1", "new"],
        "variants": [
            {
                "erp_product_id": 2009,
                "sku": "VP-STND-LYRA",
                "barcode": "4806500400012",
                "variant_label": "Lyra",
                "uom_pack_size": 1,
                "price_php": Decimal("450.00"),
                "b2b_price_php": Decimal("320.00"),
                "b2b_moq": 5,
                "free_qty": 15,
                "allow_preorder": False,
                "effective_ribbon": "new",
                "eta_label": None,
            },
            {
                "erp_product_id": 2010,
                "sku": "VP-STND-REN",
                "barcode": "4806500400029",
                "variant_label": "Ren",
                "uom_pack_size": 1,
                "price_php": Decimal("450.00"),
                "b2b_price_php": Decimal("320.00"),
                "b2b_moq": 5,
                "free_qty": 4,
                "allow_preorder": False,
                "effective_ribbon": "new",
                "eta_label": None,
            },
        ],
    },
]


async def run_seed() -> None:
    """Insert initial collectibles catalog idempotently without duplicating existing records."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as db:
        inserted_templates = 0
        for item in SEED_CATALOG:
            existing = (
                await db.execute(
                    select(ProductTemplate).where(
                        ProductTemplate.erp_template_id == item["erp_template_id"]
                    )
                )
            ).scalar_one_or_none()
            if existing:
                continue

            variants = [ProductVariant(**v) for v in item["variants"]]
            template = ProductTemplate(
                erp_template_id=item["erp_template_id"],
                slug=item["slug"],
                name=item["name"],
                category_slug=item["category_slug"],
                franchise=item["franchise"],
                description=item["description"],
                condition_note=item["condition_note"],
                image_url=item["image_url"],
                promo_tags=item["promo_tags"],
                variants=variants,
            )
            db.add(template)
            inserted_templates += 1

        await db.commit()
        print(f"Seed complete. Inserted {inserted_templates} new product templates.")


if __name__ == "__main__":
    asyncio.run(run_seed())