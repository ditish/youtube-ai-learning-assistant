import json

with open("evaluation/chunk_inventory.json", "r", encoding="utf-8") as f:
    inventory = json.load(f)

print("Inventory type:", type(inventory).__name__)

if isinstance(inventory, dict):
    print("Top-level keys:", list(inventory.keys()))

print("\nFirst 2 records:")
print(json.dumps(inventory, indent=2, ensure_ascii=False)[:5000])