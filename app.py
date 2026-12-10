

from flask import Flask, render_template, request, redirect, url_for
import sqlite3

app = Flask(__name__)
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
            material_name TEXT,
            category TEXT,
            quantity REAL,
            unit TEXT,
            location TEXT,
            budget TEXT,
            description TEXT
        )
    """)

    connection.commit()
    connection.close()


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/list", methods=["GET", "POST"])
def list_material():

    if request.method == "POST":

        material_name = request.form["material_name"]
        category = request.form["category"]
        quantity = request.form["quantity"]
        unit = request.form["unit"]
        location = request.form["location"]
        price = request.form["price"]
        description = request.form["description"]

        connection = sqlite3.connect("matterloop.db")
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO materials
            (material_name, category, quantity, unit,
             location, price, description)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (material_name, category, quantity, unit,
              location, price, description))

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

    connection = sqlite3.connect("matterloop.db")
    cursor = connection.cursor()

    cursor.execute("""
        SELECT * FROM materials
        WHERE (material_name LIKE ? OR category LIKE ?)
        AND location LIKE ?
        ORDER BY id DESC
    """, (
        "%" + search + "%",
        "%" + search + "%",
        "%" + location + "%"
    ))

    all_materials = cursor.fetchall()

    connection.close()

    return render_template(
        "materials.html",
        materials=all_materials,
        search=search,
        location=location
    )


@app.route("/requirement", methods=["GET", "POST"])
def requirement():

    if request.method == "POST":

        material_name = request.form["material_name"]
        category = request.form["category"]
        quantity = request.form["quantity"]
        unit = request.form["unit"]
        location = request.form["location"]
        budget = request.form["budget"]
        description = request.form["description"]

        connection = sqlite3.connect("matterloop.db")
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO requirements
            (material_name, category, quantity, unit,
             location, budget, description)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (material_name, category, quantity, unit,
              location, budget, description))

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

    connection = sqlite3.connect("matterloop.db")
    cursor = connection.cursor()

    # Get the buyer's requirement
    cursor.execute(
        "SELECT * FROM requirements WHERE id = ?",
        (requirement_id,)
    )

    requirement = cursor.fetchone()

    if requirement is None:
        connection.close()
        return "Requirement not found."

    # Get all available supplier materials
    cursor.execute("SELECT * FROM materials")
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

        enough_quantity = material[3] >= requirement[3]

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

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
