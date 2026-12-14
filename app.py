import os
from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, session
import sqlite3
load_dotenv()
app = Flask(__name__)
app.config["ADMIN_PASSWORD"] = os.environ.get("ADMIN_PASSWORD")
app.secret_key = os.environ.get(
    "SECRET_KEY",
    "matterloop-development-key-change-later"
)
from werkzeug.security import generate_password_hash, check_password_hash
material_keywords = {
    "plastic": ["plastic", "pet", "hdpe", "ldpe", "polypropylene", "pp", "pvc"],
    "paper": ["paper", "cardboard", "carton", "corrugated"],
    "metal": ["metal", "steel", "iron", "aluminium", "aluminum", "copper"],
    "textile": ["textile", "fabric", "cotton", "yarn", "cloth"],
    "wood": ["wood", "timber", "sawdust", "wood chips"],
    "rubber": ["rubber", "tyre", "tire", "latex"]
}
def get_material_group(material_name):
    material_name = material_name.lower()

    for group, keywords in material_keywords.items():
        for keyword in keywords:
            if keyword in material_name:
                return group

    return None


def create_database():
    connection = sqlite3.connect("matterloop.db")
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS materials (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            material_name TEXT,
            category TEXT,
            quantity REAL,
            unit TEXT,
            location TEXT,
            price TEXT,
            description TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS requirements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            material_name TEXT,
            category TEXT,
            quantity REAL,
            unit TEXT,
            location TEXT,
            budget TEXT,
            description TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            business_name TEXT NOT NULL,
            contact_name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            phone TEXT NOT NULL,
            location TEXT NOT NULL,
            password TEXT NOT NULL,
            verification_status TEXT DEFAULT 'Unverified'
        )
    """)

    cursor.execute("PRAGMA table_info(materials)")
    columns = [column[1] for column in cursor.fetchall()]

    if "user_id" not in columns:
        cursor.execute("ALTER TABLE materials ADD COLUMN user_id INTEGER")

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS interests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            buyer_id INTEGER NOT NULL,
            supplier_id INTEGER NOT NULL,
            material_id INTEGER NOT NULL,
            message TEXT,
            status TEXT DEFAULT 'Pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("PRAGMA table_info(requirements)")
    columns = [column[1] for column in cursor.fetchall()]

    if "user_id" not in columns:
        cursor.execute("ALTER TABLE requirements ADD COLUMN user_id INTEGER")

    cursor.execute("PRAGMA table_info(users)")
    columns = [column[1] for column in cursor.fetchall()]

    if "verification_status" not in columns:
        cursor.execute("""
            ALTER TABLE users
            ADD COLUMN verification_status TEXT DEFAULT 'Unverified'
        """)

    connection.commit()
    connection.close()



@app.route("/")
def home():
    return render_template("index.html")


@app.route("/list", methods=["GET", "POST"])
def list_material():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":

        material_name = request.form["material_name"]
        category = request.form["category"]
        quantity = request.form["quantity"]
        unit = request.form["unit"]
        location = request.form["location"]
        price = request.form["price"]
        description = request.form["description"]

        user_id = session["user_id"]

        connection = sqlite3.connect("matterloop.db")
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO materials
            (material_name, category, quantity, unit,
             location, price, description, user_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (material_name, category, quantity, unit,
              location, price, description, user_id))

        connection.commit()
        connection.close()

        return render_template(
            "success.html",
            message="Material Listed Successfully!"
        )

    return render_template("list_material.html")

@app.route("/materials")
def materials():

    search = request.args.get("search", "")
    location = request.args.get("location", "")
    category = request.args.get("category", "")
    sort = request.args.get("sort", "newest")

    if sort == "price_low":
        order_by = "CAST(price AS REAL) ASC"
    elif sort == "quantity_high":
        order_by = "quantity DESC"
    else:
        order_by = "id DESC"

    connection = sqlite3.connect("matterloop.db")
    cursor = connection.cursor()

    query = f"""
        SELECT * FROM materials
        WHERE (material_name LIKE ? OR category LIKE ?)
        AND location LIKE ?
        AND category LIKE ?
        ORDER BY {order_by}
    """

    cursor.execute(query, (
        "%" + search + "%",
        "%" + search + "%",
        "%" + location + "%",
        "%" + category + "%"
    ))

    all_materials = cursor.fetchall()

    connection.close()

    return render_template(
        "materials.html",
        materials=all_materials,
        search=search,
        location=location,
        category=category,
        sort=sort
    )

@app.route("/material/<int:material_id>")
def material_details(material_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = sqlite3.connect("matterloop.db")
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            materials.id,
            materials.user_id,
            materials.material_name,
            materials.category,
            materials.quantity,
            materials.unit,
            materials.location,
            materials.price,
            materials.description,
            users.business_name,
            users.contact_name,
            users.email,
            users.phone
        FROM materials
        JOIN users ON materials.user_id = users.id
        WHERE materials.id = ?
    """, (material_id,))

    material = cursor.fetchone()

    connection.close()

    if material is None:
        return "Material not found."

    return render_template(
        "material_details.html",
        material=material
    )
@app.route("/supplier/<int:supplier_id>")
def supplier_profile(supplier_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = sqlite3.connect("matterloop.db")
    cursor = connection.cursor()

    cursor.execute("""
        SELECT id, business_name, contact_name, location
        FROM users
        WHERE id = ?
    """, (supplier_id,))

    supplier = cursor.fetchone()

    if supplier is None:
        connection.close()
        return "Supplier not found."

    cursor.execute("""
        SELECT id, material_name, category, quantity,
               unit, location, price, description
        FROM materials
        WHERE user_id = ?
        ORDER BY id DESC
    """, (supplier_id,))

    materials = cursor.fetchall()

    connection.close()

    return render_template(
        "supplier_profile.html",
        supplier=supplier,
        materials=materials
    )
@app.route("/requirement", methods=["GET", "POST"])
def requirement():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":

        material_name = request.form["material_name"]
        category = request.form["category"]
        quantity = request.form["quantity"]
        unit = request.form["unit"]
        location = request.form["location"]
        budget = request.form["budget"]
        description = request.form["description"]

        user_id = session["user_id"]

        connection = sqlite3.connect("matterloop.db")
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO requirements
            (material_name, category, quantity, unit,
             location, budget, description, user_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (material_name, category, quantity, unit,
              location, budget, description, user_id))

        requirement_id = cursor.lastrowid

        connection.commit()
        connection.close()

        return render_template(
            "success.html",
            message="Requirement Submitted Successfully!",
            requirement_id=requirement_id
        )

    return render_template("requirement.html")


    

@app.route("/matches/<int:requirement_id>")
def find_matches(requirement_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = sqlite3.connect("matterloop.db")
    cursor = connection.cursor()

    # Get this user's requirement
    cursor.execute("""
        SELECT id, material_name, category, quantity,
               unit, location, budget, description, user_id
        FROM requirements
        WHERE id = ? AND user_id = ?
    """, (requirement_id, session["user_id"]))

    requirement = cursor.fetchone()

    if requirement is None:
        connection.close()
        return "Requirement not found."

    # Get materials along with supplier contact details
    cursor.execute("""
        SELECT
            materials.id,
            materials.material_name,
            materials.category,
            materials.quantity,
            materials.unit,
            materials.location,
            materials.price,
            materials.description,
            materials.user_id,
            users.business_name,
            users.contact_name,
            users.email,
            users.phone
        FROM materials
        JOIN users ON materials.user_id = users.id
    """)

    all_materials = cursor.fetchall()
    connection.close()

    matches = []

    for material in all_materials:

        supplier_group = get_material_group(material[1])
        buyer_group = get_material_group(requirement[1])

        same_material = (
            material[1].strip().lower() == requirement[1].strip().lower()
            or material[2].strip().lower() == requirement[2].strip().lower()
            or (
                supplier_group is not None
                and supplier_group == buyer_group
            )
        )

        enough_quantity = float(material[3]) >= float(requirement[3])

        same_unit = (
            material[4].strip().lower() == requirement[4].strip().lower()
        )

        same_location = (
            material[5].strip().lower() == requirement[5].strip().lower()
        )

        if same_material and enough_quantity and same_unit and same_location:
            matches.append(material)

    return render_template(
        "matches.html",
        requirement=requirement,
        matches=matches
    )




create_database()

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        business_name = request.form["business_name"]
        contact_name = request.form["contact_name"]
        email = request.form["email"].strip().lower()
        phone = request.form["phone"]
        location = request.form["location"]
        password = request.form["password"]

        hashed_password = generate_password_hash(password)

        conn = sqlite3.connect("matterloop.db")
        cursor = conn.cursor()

        try:
            cursor.execute("""
                INSERT INTO users
                (business_name, contact_name, email, phone, location, password)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (business_name, contact_name, email, phone, location, hashed_password))

            conn.commit()
            conn.close()

            return redirect(url_for("login"))

        except sqlite3.IntegrityError:
            conn.close()
            return "This email is already registered. Please use another email."

    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form["email"].strip().lower()
        password = request.form["password"]

        conn = sqlite3.connect("matterloop.db")
        cursor = conn.cursor()

        cursor.execute(
            "SELECT * FROM users WHERE email = ?", (email,)
        )

        user = cursor.fetchone()
        conn.close()

        if user and check_password_hash(user[6], password):
            session["user_id"] = user[0]
            session["business_name"] = user[1]

            return redirect(url_for("dashboard"))

        return "Invalid email or password. Please try again."

    return render_template("login.html")

@app.route("/my_listings")
def my_listings():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = sqlite3.connect("matterloop.db")
    cursor = connection.cursor()

    user_id = session["user_id"]

    cursor.execute("""
        SELECT id, material_name, category, quantity, unit,
       location, price, description
FROM materials
WHERE user_id = ?
    """, (user_id,))

    materials = cursor.fetchall()

    connection.close()

    return render_template(
        "my_listings.html",
        materials=materials
    )
@app.route("/edit_listing/<int:material_id>", methods=["GET", "POST"])
def edit_listing(material_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = sqlite3.connect("matterloop.db")
    cursor = connection.cursor()

    if request.method == "POST":

        material_name = request.form["material_name"]
        category = request.form["category"]
        quantity = request.form["quantity"]
        unit = request.form["unit"]
        location = request.form["location"]
        price = request.form["price"]
        description = request.form["description"]

        cursor.execute("""
            UPDATE materials
            SET material_name = ?, category = ?, quantity = ?,
                unit = ?, location = ?, price = ?, description = ?
            WHERE id = ? AND user_id = ?
        """, (
            material_name, category, quantity, unit,
            location, price, description,
            material_id, session["user_id"]
        ))

        connection.commit()
        connection.close()

        return redirect(url_for("my_listings"))

    cursor.execute("""
        SELECT id, material_name, category, quantity, unit,
               location, price, description
        FROM materials
        WHERE id = ? AND user_id = ?
    """, (material_id, session["user_id"]))

    material = cursor.fetchone()

    connection.close()

    if material is None:
        return "Listing not found."

    return render_template("edit_material.html", material=material)
@app.route("/delete_requirement/<int:requirement_id>", methods=["POST"])
def delete_requirement(requirement_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = sqlite3.connect("matterloop.db")
    cursor = connection.cursor()

    cursor.execute("""
        DELETE FROM requirements
        WHERE id = ? AND user_id = ?
    """, (requirement_id, session["user_id"]))

    connection.commit()
    connection.close()

    return redirect(url_for("my_requirements"))
@app.route("/edit_requirement/<int:requirement_id>", methods=["GET", "POST"])
def edit_requirement(requirement_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = sqlite3.connect("matterloop.db")
    cursor = connection.cursor()

    cursor.execute("""
        SELECT id, material_name, category, quantity,
               unit, location, budget, description
        FROM requirements
        WHERE id = ? AND user_id = ?
    """, (requirement_id, session["user_id"]))

    requirement = cursor.fetchone()

    if requirement is None:
        connection.close()
        return "Requirement not found."

    if request.method == "POST":

        material_name = request.form["material_name"]
        category = request.form["category"]
        quantity = request.form["quantity"]
        unit = request.form["unit"]
        location = request.form["location"]
        budget = request.form["budget"]
        description = request.form["description"]

        cursor.execute("""
            UPDATE requirements
            SET material_name = ?, category = ?, quantity = ?,
                unit = ?, location = ?, budget = ?, description = ?
            WHERE id = ? AND user_id = ?
        """, (
            material_name, category, quantity, unit,
            location, budget, description,
            requirement_id, session["user_id"]
        ))

        connection.commit()
        connection.close()

        return redirect(url_for("my_requirements"))

    connection.close()

    return render_template(
        "edit_requirement.html",
        requirement=requirement
    )
@app.route("/express_interest/<int:material_id>", methods=["POST"])
def express_interest(material_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = sqlite3.connect("matterloop.db")
    cursor = connection.cursor()

    buyer_id = session["user_id"]
    message = request.form.get("message", "").strip()

    cursor.execute(
        "SELECT user_id FROM materials WHERE id = ?",
        (material_id,)
    )

    material = cursor.fetchone()

    if material is None:
        connection.close()
        return "Material not found."

    supplier_id = material[0]

    if buyer_id == supplier_id:
        connection.close()
        return "You cannot express interest in your own listing."

    cursor.execute("""
        INSERT INTO interests
        (buyer_id, supplier_id, material_id, message)
        VALUES (?, ?, ?, ?)
    """, (buyer_id, supplier_id, material_id, message))

    connection.commit()
    connection.close()
    return render_template(
    "success.html",
    message="Your interest has been sent successfully!"
)
@app.route("/supplier_enquiries")
def supplier_enquiries():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = sqlite3.connect("matterloop.db")
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            interests.id,
            materials.material_name,
            users.business_name,
            users.contact_name,
            users.email,
            users.phone,
            interests.message,
            interests.status,
            interests.created_at
        FROM interests
        JOIN users ON interests.buyer_id = users.id
        JOIN materials ON interests.material_id = materials.id
        WHERE interests.supplier_id = ?
        ORDER BY interests.created_at DESC
    """, (session["user_id"],))

    enquiries = cursor.fetchall()

    connection.close()

    return render_template(
        "supplier_enquiries.html",
        enquiries=enquiries
    )
@app.route("/update_interest/<int:interest_id>", methods=["POST"])
def update_interest(interest_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    status = request.form["status"]

    if status not in ["Accepted", "Rejected"]:
        return "Invalid status."

    connection = sqlite3.connect("matterloop.db")
    cursor = connection.cursor()

    cursor.execute("""
        UPDATE interests
        SET status = ?
        WHERE id = ? AND supplier_id = ?
    """, (status, interest_id, session["user_id"]))

    connection.commit()
    connection.close()

    return redirect(url_for("supplier_enquiries"))
@app.route("/my_sent_enquiries")
def my_sent_enquiries():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = sqlite3.connect("matterloop.db")
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            materials.material_name,
            users.business_name,
            interests.message,
            interests.status,
            interests.created_at
        FROM interests
        JOIN materials ON interests.material_id = materials.id
        JOIN users ON interests.supplier_id = users.id
        WHERE interests.buyer_id = ?
        ORDER BY interests.created_at DESC
    """, (session["user_id"],))

    enquiries = cursor.fetchall()
    connection.close()

    return render_template(
        "my_sent_enquiries.html",
        enquiries=enquiries
    )
@app.route("/delete_listing/<int:material_id>", methods=["POST"])
def delete_listing(material_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = sqlite3.connect("matterloop.db")
    cursor = connection.cursor()

    cursor.execute("""
        DELETE FROM materials
        WHERE id = ? AND user_id = ?
    """, (material_id, session["user_id"]))

    connection.commit()
    connection.close()

    return redirect(url_for("my_listings"))
@app.route("/my_account")
def my_account():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = sqlite3.connect("matterloop.db")
    cursor = connection.cursor()

    user_id = session["user_id"]

    cursor.execute("""
        SELECT id, business_name, contact_name, email, phone, location, verification_status
        FROM users
        WHERE id = ?
    """, (user_id,))

    user = cursor.fetchone()

    cursor.execute(
        "SELECT COUNT(*) FROM materials WHERE user_id = ?",
        (user_id,)
    )
    material_count = cursor.fetchone()[0]

    cursor.execute(
        "SELECT COUNT(*) FROM requirements WHERE user_id = ?",
        (user_id,)
    )
    requirement_count = cursor.fetchone()[0]

    connection.close()

    return render_template(
        "my_account.html",
        user=user,
        material_count=material_count,
        requirement_count=requirement_count
    )
@app.route("/request_verification", methods=["POST"])
def request_verification():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = sqlite3.connect("matterloop.db")
    cursor = connection.cursor()

    cursor.execute("""
        UPDATE users
        SET verification_status = 'Pending Review'
        WHERE id = ? AND verification_status = 'Unverified'
    """, (session["user_id"],))

    connection.commit()
    connection.close()

    return redirect(url_for("my_account"))
@app.route("/my_requirements")
def my_requirements():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = sqlite3.connect("matterloop.db")
    cursor = connection.cursor()

    cursor.execute("""
        SELECT id, material_name, category, quantity,
               unit, location, budget, description
        FROM requirements
        WHERE user_id = ?
    """, (session["user_id"],))

    requirements = cursor.fetchall()

    connection.close()

    return render_template(
        "my_requirements.html",
        requirements=requirements
    )
@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = sqlite3.connect("matterloop.db")
    cursor = connection.cursor()

    cursor.execute("""
        SELECT COUNT(*)
        FROM interests
        WHERE buyer_id = ? AND status != 'Pending'
    """, (session["user_id"],))

    response_count = cursor.fetchone()[0]

    connection.close()

    return render_template(
        "dashboard.html",
        response_count=response_count
    )

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():

    if request.method == "POST":
        password = request.form["password"]

        if app.config["ADMIN_PASSWORD"] and password == app.config["ADMIN_PASSWORD"]:
            session["is_admin"] = True
            return redirect(url_for("admin_verifications"))

        return "Invalid admin password."

    return render_template("admin_login.html")
@app.route("/admin/verifications")
def admin_verifications():

    if not session.get("is_admin"):
        return redirect(url_for("admin_login"))

    connection = sqlite3.connect("matterloop.db")
    cursor = connection.cursor()

    cursor.execute("""
        SELECT id, business_name, contact_name, email, phone, location
        FROM users
        WHERE verification_status = 'Pending Review'
    """)

    businesses = cursor.fetchall()

    connection.close()

    return render_template(
        "admin_verifications.html",
        businesses=businesses
    )
@app.route("/admin/update_verification/<int:user_id>", methods=["POST"])
def update_verification(user_id):

    if not session.get("is_admin"):
        return redirect(url_for("admin_login"))

    status = request.form["status"]

    if status not in ["Verified", "Rejected"]:
        return "Invalid status."

    connection = sqlite3.connect("matterloop.db")
    cursor = connection.cursor()

    cursor.execute("""
        UPDATE users
        SET verification_status = ?
        WHERE id = ? AND verification_status = 'Pending Review'
    """, (status, user_id))

    connection.commit()
    connection.close()

    return redirect(url_for("admin_verifications"))
@app.route("/admin/logout")
def admin_logout():

    session.pop("is_admin", None)

    return redirect(url_for("admin_login"))
@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("login"))    
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)