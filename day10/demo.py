"""Follow five reviews through the flow. Run:  python demo.py"""
from checker import check
from review_flow import ReviewShop

shop = ReviewShop()
shop.add_product("shoes")
buyers = ["asha", "ben", "chitra", "dev", "esha"]
for buyer in buyers:
    shop.deliver(buyer, "shoes")   # delivered: the right to review

reviews = {
    "asha": (5, "Very comfortable, I walk five kilometres in them"),
    "ben": (1, "Call me on 98765 43210 for a better deal"),     # personal information
    "chitra": (1, "stupid shoes, total scam"),                   # abusive language
    "dev": (4, "ok"),                                            # too short to judge: a person decides
    "esha": (5, "Great grip. Visit www.cheap-shoes.example"),    # spam link
}
ids = {name: shop.submit(name, "shoes", *review) for name, review in reviews.items()}


def show(title: str) -> None:
    print(f"\n== {title}")
    print("   public reviews:", [r["text"][:28] for r in shop.public_reviews("shoes")])
    print("   rating shown  :", shop.rating("shoes"))
    for name in buyers:
        mine = shop.my_review(name, "shoes")
        print(f"   {name:7} sees their own review as {mine['status']:12} {mine['reason'] or ''}")


show("1. just saved: everything is PENDING, nothing is public, nothing counted")
print("\n   (the AI part is off here: nothing has been checked, and the shop still works)")

shop.run_checker(check)
show("2. after the checker: one approved, three rejected, one waiting for the admin")
print("   admin queue   :", [q["text"] for q in shop.needs_review()])

shop.admin_decide(ids["dev"], approve=True)
show("3. the admin approved the waiting review: the stars and the count are recomputed")

print("\n== 4. a late, duplicate verdict changes nothing")
print("   apply the same verdict again ->", shop.apply_verdict(ids["asha"], "APPROVE"), "(False = nothing changed)")
print("   rating still                 ->", shop.rating("shoes"))
