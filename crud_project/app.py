import os
from bson import ObjectId
from flask import Flask, render_template, request, redirect, url_for
from pymongo import MongoClient

app = Flask(__name__)

# From ConfigMap
DB_HOST = os.getenv("DB_HOST", "localhost:27017")
DB_NAME = os.getenv("DB_NAME", "cruddb")
# From Secret
DB_USER = os.getenv("MONGO_USERNAME", "")
DB_PASS = os.getenv("MONGO_PASSWORD", "")

client = MongoClient(f"mongodb://{DB_USER}:{DB_PASS}@{DB_HOST}/?authSource=admin")
items = client[DB_NAME]["items"]


@app.route("/")
def index():
    return render_template("index.html", items=list(items.find()))


@app.route("/add", methods=["POST"])
def add():
    name = request.form["name"].strip()
    if name:
        items.insert_one({"name": name})
    return redirect(url_for("index"))


@app.route("/update/<id>", methods=["POST"])
def update(id):
    name = request.form["name"].strip()
    if name:
        items.update_one({"_id": ObjectId(id)}, {"$set": {"name": name}})
    return redirect(url_for("index"))


@app.route("/delete/<id>", methods=["POST"])
def delete(id):
    items.delete_one({"_id": ObjectId(id)})
    return redirect(url_for("index"))


@app.route("/health")
def health():
    client.admin.command("ping")
    return "ok"


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
