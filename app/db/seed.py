import random
import uuid
from faker import Faker
from sqlalchemy import text
from app.db.connection import SessionPrimary, primary_engine
from app.embeddings.local import LocalEmbeddingProvider

fake = Faker()
Faker.seed(42)
random.seed(42)

KB_SAMPLE_ARTICLES = [
    {
        "title": "Refund Policy and Processing",
        "body": "Customers can request a full refund within 30 days of purchase for any tier. Refunds are processed back to original payment methods within 3 to 5 business days. Enterprise accounts require approval from finance."
    },
    {
        "title": "SLA and Uptime Guarantees",
        "body": "Enterprise customers are guaranteed 99.99% system uptime with 24/7 priority phone and ticket support. Support responses for urgent priority issues are guaranteed within 15 minutes."
    },
    {
        "title": "Password Reset and Account Recovery",
        "body": "To reset your password, click on Forgot Password on the login page. An email with a secure single-use link will be sent to your registered address valid for 1 hour."
    },
    {
        "title": "API Rate Limits and Quotas",
        "body": "Free tier accounts are limited to 1,000 requests per day. Pro accounts receive 50,000 requests per day. Enterprise accounts have custom rate limits and dedicated infrastructure."
    },
    {
        "title": "Billing Cycle and Invoicing",
        "body": "Subscriptions bill automatically at the start of each billing period (monthly or annually). Invoices are delivered in PDF format via email and can be downloaded from the billing dashboard."
    },
    {
        "title": "Data Export and Backup Guidelines",
        "body": "Customers can export all customer and ticket data in JSON or CSV formats at any time. Automatic daily database backups are retained for 30 days for disaster recovery."
    },
    {
        "title": "Managing User Permissions and Roles",
        "body": "Organization admins can invite team members and assign roles: Admin, Manager, Agent, or Read-Only Viewer. Access controls take effect immediately."
    },
    {
        "title": "Integration with Third-Party Webhooks",
        "body": "Webhooks can be configured in Account Settings to trigger events on ticket creation, status updates, or customer updates using HMAC signature verification."
    },
    {
        "title": "Security, Encryption and Compliance",
        "body": "All data is encrypted in transit using TLS 1.3 and at rest using AES-256 encryption. Our platform is SOC 2 Type II certified and GDPR compliant."
    },
    {
        "title": "Troubleshooting API Authentication Errors",
        "body": "HTTP 401 Unauthorized errors indicate invalid or expired API tokens. HTTP 429 Too Many Requests indicates rate limits have been exceeded."
    }
]


def seed_database():
    print("Initializing Database tables & schema...")
    db = SessionPrimary()
    embedding_provider = LocalEmbeddingProvider()

    try:
        # Clear existing data safely
        db.execute(text("TRUNCATE TABLE ticket_assignments, ticket_messages, tickets, agents, customers, kb_articles, query_audit CASCADE;"))
        db.commit()

        print("Seeding Customers...")
        customers = []
        plan_tiers = ["free", "pro", "enterprise"]
        for _ in range(50):
            c_id = str(uuid.uuid4())
            name = fake.name()
            email = fake.unique.email()
            tier = random.choice(plan_tiers)
            db.execute(
                text("INSERT INTO customers (id, name, email, plan_tier) VALUES (:id, :name, :email, :tier)"),
                {"id": c_id, "name": name, "email": email, "tier": tier}
            )
            customers.append(c_id)

        print("Seeding Agents...")
        agents = []
        teams = ["Tier 1 Support", "Escalations", "Billing", "Enterprise Support"]
        for _ in range(10):
            a_id = str(uuid.uuid4())
            name = fake.name()
            team = random.choice(teams)
            db.execute(
                text("INSERT INTO agents (id, name, team) VALUES (:id, :name, :team)"),
                {"id": a_id, "name": name, "team": team}
            )
            agents.append(a_id)

        print("Seeding Tickets & Messages...")
        statuses = ["open", "pending", "resolved", "closed"]
        priorities = ["low", "medium", "high", "urgent"]

        for i in range(100):
            t_id = str(uuid.uuid4())
            c_id = random.choice(customers)
            subject = fake.sentence(nb_words=6)
            status = random.choice(statuses)
            priority = random.choice(priorities)
            created_at = fake.date_time_this_month()
            resolved_at = fake.date_time_this_month() if status == "resolved" else None

            db.execute(
                text("""
                    INSERT INTO tickets (id, customer_id, subject, status, priority, created_at, resolved_at)
                    VALUES (:id, :c_id, :subject, :status, :priority, :created_at, :resolved_at)
                """),
                {
                    "id": t_id,
                    "c_id": c_id,
                    "subject": subject,
                    "status": status,
                    "priority": priority,
                    "created_at": created_at,
                    "resolved_at": resolved_at,
                }
            )

            # Ticket message
            m_id = str(uuid.uuid4())
            db.execute(
                text("""
                    INSERT INTO ticket_messages (id, ticket_id, author_role, body, created_at)
                    VALUES (:id, :t_id, 'customer', :body, :created_at)
                """),
                {
                    "id": m_id,
                    "t_id": t_id,
                    "body": fake.paragraph(nb_sentences=3),
                    "created_at": created_at,
                }
            )

            # Assign agent to some tickets
            if random.random() > 0.3:
                a_id = random.choice(agents)
                db.execute(
                    text("""
                        INSERT INTO ticket_assignments (ticket_id, agent_id, assigned_at)
                        VALUES (:t_id, :a_id, :created_at)
                        ON CONFLICT DO NOTHING
                    """),
                    {"t_id": t_id, "a_id": a_id, "created_at": created_at}
                )

        print("Seeding KB Articles with Vector Embeddings...")
        for article in KB_SAMPLE_ARTICLES:
            art_id = str(uuid.uuid4())
            title = article["title"]
            body = article["body"]
            vector = embedding_provider.embed_text(f"{title}\n{body}")
            vector_str = f"[{','.join(str(x) for x in vector)}]"

            db.execute(
                text("""
                    INSERT INTO kb_articles (id, title, body, embedding)
                    VALUES (:id, :title, :body, :vector)
                """),
                {"id": art_id, "title": title, "body": body, "vector": vector_str}
            )

        db.commit()
        print("Database successfully seeded with synthetic data!")
    except Exception as e:
        db.rollback()
        print(f"Error seeding database: {e}")
        raise e
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
