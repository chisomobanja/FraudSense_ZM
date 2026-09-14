"""
Seed demo data: entities, relationships, screenshot samples, scam reports,
and intelligence data so that /entities, /screenshots, /leads, /intelligence display real data.
Idempotent: skips if entities already exist.
"""
import asyncio
import os
import sys
import uuid
import random
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from sqlalchemy import select, func
from app.database import AsyncSessionLocal
from app.models.user import User
from app.models.entity import Entity, EntityRelationship, EntityType
from app.models.screenshot_sample import ScreenshotSample, ScreenshotStatus
from app.models.community import ScamReport, ReportStatus
from app.models.lead_intelligence import LeadInvestigation, LeadFinding, InputType, RiskLevel, FindingStatus

ZAMBIAN_NAMES = [
    "Banda", "Mwale", "Phiri", "Tembo", "Zulu", "Banda", "Simwanza", "Mulenga",
    "Mwamba", "Chanda", "Mkandawire", "Mbewe", "Sakala", "Kasonde", "Mwila",
]
ZAMBIAN_FIRST_NAMES = [
    "John", "Grace", "Peter", "Mary", "James", "Sarah", "David", "Elizabeth",
    "Michael", "Catherine", "Joseph", "Dorothy", "Samuel", "Agnes", "Patrick",
]

PROVIDERS = ["mtn", "airtel", "zamtel", "zanaco", "fnb"]
MERCHANT_CATEGORIES = ["mobile_money_transfer", "retail", "airtime", "utility", "betting", "crypto"]
CITIES = ["Lusaka", "Ndola", "Kitwe", "Livingstone", "Kabwe", "Chingola", "Mufulira"]

FRAUD_SCENARIOS = [
    {"type": "ATO", "fraud_ratio": 0.3, "desc": "Account takeover"},
    {"type": "money_mule", "fraud_ratio": 0.5, "desc": "Money mule network"},
    {"type": "phishing", "fraud_ratio": 0.2, "desc": "Phishing campaign"},
    {"type": "synthetic", "fraud_ratio": 0.4, "desc": "Synthetic identity"},
]


def fake_phone(prefix: str = "097") -> str:
    return prefix + "".join(str(random.randint(0, 9)) for _ in range(7))


def fake_amount(fraud: bool = False) -> float:
    if fraud:
        return round(random.uniform(5000, 150000), 2)
    return round(random.uniform(10, 5000), 2)


async def seed():
    async with AsyncSessionLocal() as db:
        # Get admin user for ownership
        admin = await db.scalar(select(User).order_by(User.created_at.asc()))
        if not admin:
            print("ERROR: No users found. Run seed_data.py first.")
            return
        admin_id = admin.id

        print(f"==> Seeding demo data (user: {admin.email})...")

        # ── Generate 50 entities ──────────────────────────────────────────────
        entities_data = []
        entity_objects = {}

        existing_entities = await db.scalar(select(func.count(Entity.id))) or 0
        if existing_entities == 0:
            for i in range(50):
                is_fraud = random.random() < 0.25
                etype = random.choice(list(EntityType))
                ext_id = fake_phone() if etype in (EntityType.PHONE, EntityType.ACCOUNT) else f"ext_{uuid.uuid4().hex[:8]}"
                name = f"{random.choice(ZAMBIAN_FIRST_NAMES)} {random.choice(ZAMBIAN_NAMES)}"

                entity = Entity(
                    entity_type=etype,
                    external_id=ext_id,
                    display_name=name if etype in (EntityType.PERSON, EntityType.ORGANIZATION) else ext_id,
                    risk_score=round(random.uniform(0.05, 0.95 if is_fraud else 0.4), 2),
                    is_flagged=is_fraud,
                    transaction_count=random.randint(1, 200),
                    total_volume=round(random.uniform(100, 500000), 2),
                    first_seen=datetime.utcnow() - timedelta(days=random.randint(1, 365)),
                    last_seen=datetime.utcnow() - timedelta(hours=random.randint(0, 720)),
                )
                db.add(entity)
                entities_data.append((entity, is_fraud, ext_id))
                entity_objects[entity.id] = entity

            await db.flush()
            print(f"  Created {len(entities_data)} entities")
        else:
            result = await db.execute(select(Entity).limit(50))
            existing_entity_rows = result.scalars().all()
            entity_objects = {entity.id: entity for entity in existing_entity_rows}
            print(f"  Entities already present ({existing_entities}); skipping entity seed")

        # ── Generate relationships ────────────────────────────────────────────
        existing_relationships = await db.scalar(select(func.count(EntityRelationship.id))) or 0
        rel_count = 0
        rel_types = ["transferred_to", "owns", "uses", "connected_to", "reported_in", "linked_to"]

        # Create clusters of connected entities
        if existing_relationships == 0 and len(entity_objects) >= 2:
            for _ in range(30):
                src = random.choice(list(entity_objects.keys()))
                tgt = random.choice(list(entity_objects.keys()))
                if src == tgt:
                    continue

                rel = EntityRelationship(
                    source_entity_id=src,
                    target_entity_id=tgt,
                    relationship_type=random.choice(rel_types),
                    strength=round(random.uniform(0.1, 1.0), 2),
                    evidence={"source": "transaction_graph", "confidence": random.uniform(0.5, 1.0)},
                )
                db.add(rel)
                rel_count += 1

            await db.flush()
            print(f"  Created {rel_count} relationships")
        else:
            print(f"  Relationships already present ({existing_relationships}); skipping relationship seed")

        # ── Generate screenshot samples ───────────────────────────────────────
        screenshots = []
        existing_screenshots = await db.scalar(select(func.count(ScreenshotSample.id))) or 0
        existing_pending = await db.scalar(
            select(func.count(ScreenshotSample.id)).where(ScreenshotSample.status == ScreenshotStatus.PENDING)
        ) or 0
        screenshots_to_create = max(0, 25 - existing_screenshots, 6 - existing_pending)
        for i in range(screenshots_to_create):
            is_fraud = random.random() < 0.3
            status = ScreenshotStatus.PENDING if existing_pending + i < 6 else random.choice([ScreenshotStatus.ANNOTATED, ScreenshotStatus.ANNOTATED, ScreenshotStatus.PENDING, ScreenshotStatus.REJECTED])
            reviewed = admin_id if status != ScreenshotStatus.PENDING else None

            ss = ScreenshotSample(
                image_filename=f"demo_screenshot_{i}.png",
                image_url=f"/static/screenshots/demo_{i}.png",
                status=status,
                ocr_raw_text=f"K {fake_amount():.2f} - {random.choice(PROVIDERS)}",
                ocr_confidence=round(random.uniform(0.6, 0.99), 2),
                uploaded_by=admin_id,
                reviewed_by=reviewed,
                amount=fake_amount(is_fraud),
                currency="ZMW",
                sender_account=fake_phone(),
                receiver_account=fake_phone(random.choice(["096", "095", "098"])),
                provider=random.choice(PROVIDERS),
                payment_method="mobile_money",
                merchant_category=random.choice(MERCHANT_CATEGORIES),
                location_city=random.choice(CITIES),
                is_vpn=is_fraud and random.random() < 0.3,
                is_proxy=is_fraud and random.random() < 0.2,
                is_fraud=is_fraud if status == ScreenshotStatus.ANNOTATED else None,
                notes=f"{'Fraud: ' if is_fraud else 'Legit: '} sample tx from {random.choice(CITIES)}",
                created_at=datetime.utcnow() - timedelta(days=random.randint(0, 30)),
                reviewed_at=datetime.utcnow() if reviewed else None,
            )
            db.add(ss)
            screenshots.append(ss)

        await db.flush()
        print(f"  Created {len(screenshots)} screenshot samples")

        # ── Generate scam reports ─────────────────────────────────────────────
        existing_reports = await db.scalar(select(func.count(ScamReport.id))) or 0
        reports_to_create = max(0, 20 - existing_reports)
        for i in range(reports_to_create):
            phone = fake_phone()
            sr = ScamReport(
                phone_number=phone,
                scam_type=random.choice(["impersonation", "fake_loan", "phishing", "investment_scam"]),
                description=f"Report #{i}: Reported scam involving {phone}",
                reporter_email=f"reporter{i}@example.com",
                reporter_name=random.choice(ZAMBIAN_FIRST_NAMES),
                status=random.choice([ReportStatus.VERIFIED, ReportStatus.PENDING, ReportStatus.VERIFIED]),
                category=random.choice(["impersonation", "loan_fraud", "phishing", "investment_fraud"]),
                created_at=datetime.utcnow() - timedelta(days=random.randint(0, 60)),
            )
            db.add(sr)

        print(f"  Created {reports_to_create} scam reports")

        # ── Generate lead investigations ──────────────────────────────────────
        risk_levels = [RiskLevel.SAFE, RiskLevel.SUSPICIOUS, RiskLevel.LIKELY_FRAUD, RiskLevel.CONFIRMED_SCAM]
        existing_leads = await db.scalar(select(func.count(LeadInvestigation.id))) or 0
        leads_to_create = max(0, 10 - existing_leads)
        for i in range(leads_to_create):
            input_type = random.choice([InputType.DOMAIN, InputType.PHONE, InputType.EMAIL, InputType.COMPANY])
            risk = random.choice(risk_levels)
            score = random.uniform(0.1, 0.95)

            if input_type == InputType.DOMAIN:
                val = f"scam-site-{i}.com"
            elif input_type == InputType.PHONE:
                val = fake_phone()
            elif input_type == InputType.EMAIL:
                val = f"user{i}@example.com"
            else:
                val = f"Company {chr(65+i)} Ltd"

            inv = LeadInvestigation(
                input_type=input_type,
                input_value=val,
                normalized_value=val.lower(),
                overall_score=round(score * 100, 1),
                risk_level=risk,
                verdict=risk.name.replace("_", " ").title(),
                summary=f"Investigation of {val}: {len([1])} findings, {random.randint(0,3)} critical" if score > 0.5 else "No significant red flags detected",
                finding_count=random.randint(2, 10),
                critical_count=random.randint(0, 3),
                warning_count=random.randint(0, 4),
                info_count=random.randint(0, 5),
                clean_count=random.randint(0, 3),
                completed=True,
                created_by=admin_id,
                created_at=datetime.utcnow() - timedelta(days=random.randint(0, 30)),
                completed_at=datetime.utcnow() - timedelta(hours=random.randint(0, 72)),
            )
            db.add(inv)
            await db.flush()

            for ftype in ["whois", "ssl", "website_reputation", "hosting_intel", "email_breach"]:
                f_status = random.choice(list(FindingStatus))
                finding = LeadFinding(
                    investigation_id=inv.id,
                    check_type=ftype,
                    status=f_status,
                    title=f"{ftype.replace('_', ' ').title()}: {f_status.name.title()} finding",
                    description=f"Auto-generated demo finding for {val}",
                    score_impact=round(random.uniform(-0.3, 0.15), 2),
                    source="Demo Seed",
                    source_url=f"https://{val}" if input_type == InputType.DOMAIN else None,
                    details={"demo": True, ftype: "simulated"},
                    occurred_at=datetime.utcnow() - timedelta(days=random.randint(0, 365)),
                )
                db.add(finding)

            await db.flush()

        print(f"  Created {leads_to_create} lead investigations with findings")

        await db.commit()
        print("==> Demo data seeding complete!")
        print("    Entities, relationships, screenshots, scam reports, and leads populated.")


if __name__ == "__main__":
    asyncio.run(seed())
