#!/usr/bin/env python3
"""쉐프온킵(ChefOnKeep) 상품 데이터·링크 설정 생성 스크립트.
data/products.json 과 data/links.json 을 만든다. (검색 URL은 키워드로 자동 인코딩)
"""
import json
import os
from urllib.parse import quote

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")

STORES = {
    "coupang": {"label": "쿠팡 추천", "template": "https://www.coupang.com/np/search?q={q}"},
    "ali": {"label": "알리 K-Venue", "template": "https://ko.aliexpress.com/w/wholesale-{q}.html"},
    "temu": {"label": "테무 로컬", "template": "https://www.temu.com/kr/search_result.html?search_key={q}"},
}

# (id, name, desc, price, emoji, category, store, keyword)
ITEMS = [
    # ---------- 🥬 신선·냉장 ----------
    ("egg", "계란", "신선한 대란 30구, 매일 아침 기본 재료", "6,000~9,000원", "🥚", "fresh", "coupang", "계란 30구"),
    ("tofu", "두부", "찌개·부침 겸용 1모, 소비기한이 짧아 자주 사는 신선식품", "1,000~2,500원", "🧊", "fresh", "coupang", "두부"),
    ("green-onion", "대파", "한 단이면 국·찌개 양념 걱정 끝", "2,500~4,500원", "🌿", "fresh", "coupang", "대파"),
    ("pork", "돼지고기", "앞다리·삼겹살 1kg, 소분 냉동해 두기 좋아요", "12,000~22,000원", "🥩", "fresh", "coupang", "돼지고기 1kg"),
    ("milk", "우유", "흰 우유 1L 묶음(2~4입), 아침마다 한 잔", "5,500~9,000원", "🥛", "fresh", "coupang", "우유 1L"),
    ("onion", "양파", "국내산 양파 3kg 한 망, 한 달 넉넉히", "4,500~7,500원", "🧅", "fresh", "coupang", "양파 3kg"),
    ("ssam", "쌈채소", "상추·깻잎·로메인 모둠, 고기와 함께", "2,500~4,500원", "🥬", "fresh", "coupang", "쌈채소"),
    ("spinach", "시금치", "나물·된장국용 국내산 시금치 한 단", "2,000~3,500원", "🥗", "fresh", "coupang", "시금치"),
    ("woosamgyeop", "우삼겹", "미국산 프리미엄 우삼겹 250g×8팩(2kg)", "22,000~25,000원", "🥓", "fresh", "coupang", "우삼겹 2kg"),
    ("perilla", "깻잎", "향긋한 깻잎 30장, 쌈·장아찌용", "1,500~3,000원", "🍃", "fresh", "coupang", "깻잎"),
    # ---------- 🥜 가공·견과·간식 ----------
    ("nuts100", "하루견과 100봉", "20g×100봉 넛츠피아 스윗넛츠 플러스 (12-20 최저 23,200원)", "23,200~29,000원", "🥜", "pantry", "coupang", "하루견과 100봉"),
    ("red-peanut", "빨강땅콩", "고소한 볶음 빨강땅콩 1kg, 간식·조청용", "5,800~8,500원", "🫘", "pantry", "temu", "빨강땅콩 1kg"),
    ("olive-oil", "올리브유", "엑스트라버진 올리브유 500ml~1L, 샐러드·볶음용", "9,000~19,000원", "🫒", "pantry", "ali", "엑스트라버진 올리브유"),
    ("pasta", "파스타면", "스파게티면 500g, 2~3인분 넉넉", "1,500~3,500원", "🍝", "pantry", "ali", "스파게티면"),
    ("tuna", "통조림 참치", "살코기 참치캔 6~10입 묶음", "9,000~15,000원", "🥫", "pantry", "coupang", "참치캔"),
    ("ramen", "라면", "봉지라면 5입 묶음, 비상식량으로도", "3,800~5,500원", "🍜", "pantry", "coupang", "라면 5입"),
    ("doenjang", "된장", "재래식 된장 1kg, 찌개·국 간편하게", "4,100~8,000원", "🍲", "pantry", "coupang", "된장 1kg"),
    ("chili-powder", "고춧가루", "국내산 고춧가루 500g, 김치·양념용", "5,800~12,000원", "🌶️", "pantry", "coupang", "고춧가루 500g"),
    ("sesame-oil", "참기름", "고소한 통참깨 참기름 350ml", "6,500~12,000원", "🫗", "pantry", "coupang", "참기름"),
    ("almond", "아몬드", "구운 아몬드 1kg, 견과 간식·요거트 토핑", "8,000~13,000원", "🌰", "pantry", "ali", "아몬드 1kg"),
    # ---------- 🍽️ 주방·밀폐용기 ----------
    ("fridge-box", "냉장고 정리함", "투명 정리함으로 냉장고 칸 정돈, 2~4개 세트", "4,000~12,000원", "🧺", "kitchen", "temu", "냉장고 정리함"),
    ("silicone-container", "실리콘 밀폐용기", "반찬·국 보관 실리콘 밀폐용기 4종 세트", "9,000~18,000원", "🍱", "kitchen", "ali", "실리콘 밀폐용기"),
    ("zipper-bag", "지퍼백", "냉동·냉장 지퍼백 대/중/소 혼합 100매", "4,000~8,000원", "🛍️", "kitchen", "coupang", "지퍼백 100매"),
    ("kitchen-towel", "키친타월", "흡수 좋은 키친타월 3~6롤", "4,000~9,000원", "🧻", "kitchen", "coupang", "키친타월"),
    ("ice-tray", "실리콘 냉동 트레이", "육수·소스 소분 냉동 실리콘 트레이", "3,000~7,000원", "🧊", "kitchen", "temu", "실리콘 냉동 트레이"),
    ("measuring-cup", "계량컵", "눈금 선명한 주방 계량컵 500ml~1L", "2,000~5,000원", "🥄", "kitchen", "ali", "주방 계량컵"),
    ("seasoning-jar", "밀폐 양념통", "소금·설탕·고춧가루 밀폐 양념통 세트", "5,000~12,000원", "🧂", "kitchen", "temu", "밀폐 양념통"),
    ("storage-basket", "주방 수납 바구니", "싱크대·팬트리 수납 바구니 2~3개", "4,000~10,000원", "🗃️", "kitchen", "temu", "주방 수납 바구니"),
]

CATEGORIES = [
    {"id": "all", "label": "전체"},
    {"id": "fresh", "label": "🥬 신선·냉장"},
    {"id": "pantry", "label": "🥜 가공·견과·간식"},
    {"id": "kitchen", "label": "🍽️ 주방·밀폐용기"},
]


def search_url(store, keyword):
    return STORES[store]["template"].replace("{q}", quote(keyword, safe=""))


def main():
    os.makedirs(DATA, exist_ok=True)
    products = []
    for pid, name, desc, price, emoji, category, store, keyword in ITEMS:
        products.append({
            "id": pid,
            "name": name,
            "desc": desc,
            "price": price,
            "priceNote": "2026-12 참고",
            "category": category,
            "store": store,
            "badge": STORES[store]["label"],
            "emoji": emoji,
            "keyword": keyword,
            "url": search_url(store, keyword),
        })

    products_doc = {
        "meta": {
            "service": "쉐프온킵 (ChefOnKeep)",
            "operator": "위테크온 (WeTechOn)",
            "contact": "korbell55@gmail.com",
            "priceBasis": "2026-12 참고",
            "updatedAt": "2026-12-23",
            "note": "가격은 2026-12 기준 참고가이며 실제 가격·배송비는 각 쇼핑몰에서 확인하세요. 제휴 단축 링크는 data/links.json의 links[상품 id]에 넣으면 페이지 수정 없이 바로 바뀝니다.",
        },
        "categories": CATEGORIES,
        "products": products,
    }

    links_doc = {
        "meta": {
            "service": "쉐프온킵 (ChefOnKeep)",
            "updatedAt": "2026-12-23",
            "note": "제휴 단축 링크가 발급되면 links[상품 id]에 URL을 넣으세요. 예: {\"tofu\": \"https://link.coupang.com/a/xxxx\"}. 값이 있으면 products.json의 url보다 우선 적용됩니다. 전체 검색 URL을 바꾸려면 searchTemplates를 고치세요.",
            "storeLabels": {k: v["label"] for k, v in STORES.items()},
        },
        "searchTemplates": {k: v["template"] for k, v in STORES.items()},
        "links": {},
    }

    with open(os.path.join(DATA, "products.json"), "w", encoding="utf-8") as f:
        json.dump(products_doc, f, ensure_ascii=False, indent=2)
        f.write("\n")
    with open(os.path.join(DATA, "links.json"), "w", encoding="utf-8") as f:
        json.dump(links_doc, f, ensure_ascii=False, indent=2)
        f.write("\n")

    counts = {}
    for p in products:
        counts[p["category"]] = counts.get(p["category"], 0) + 1
    print("products:", len(products), counts)
    print("stores:", {s: sum(1 for p in products if p["store"] == s) for s in STORES})


if __name__ == "__main__":
    main()
