from flask import Blueprint, abort, render_template


guide_bp = Blueprint("guide", __name__)


ALLERGY_GUIDE_DATA = {
    "pollen-allergy": {
        "name": "Pollen Allergy",
        "image": "img/pollen-allergy.svg",
        "short_description": "Reaction to airborne outdoor pollen, especially during higher-exposure periods.",
        "full_explanation": "Pollen allergy happens when the immune system reacts too strongly to airborne pollen particles. It is common during active outdoor pollination periods and may become worse on dry, windy days.",
        "causes": ["Outdoor pollen", "Windy days", "Open-window exposure", "Extended time outside"],
        "symptoms": ["Sneezing", "Runny nose", "Itchy eyes", "Congestion", "Scratchy throat"],
        "precautions": [
            "Keep windows closed during heavy-pollen hours.",
            "Shower and change clothes after outdoor activity.",
            "Avoid outdoor exercise when pollen levels are very high.",
        ],
        "prevention": [
            "Track local pollen conditions regularly.",
            "Use sunglasses or a face covering when needed.",
        ],
        "effects": [
            "Poor sleep from blocked nose",
            "Reduced concentration",
            "Worsening of breathing discomfort in sensitive users",
        ],
        "recommendations": [
            "Create an indoor clean-air routine after coming home.",
            "Plan activities later in the day if mornings trigger symptoms.",
        ],
        "home_care": [
            "Wash face and hair after outdoor exposure.",
            "Use clean bedding and keep surfaces dust-free.",
        ],
        "medical_help": "Get medical help if symptoms become severe, breathing feels difficult, or home care is not enough.",
        "treatment_awareness": "Doctors may advise trigger management, symptom-relief medicines, or other allergy care plans based on severity.",
    },
    "dust-allergy": {
        "name": "Dust Allergy",
        "image": "img/dust-allergy.svg",
        "short_description": "Reaction to dust mites and indoor particles found in bedding, fabrics, and room surfaces.",
        "full_explanation": "Dust allergy is often linked to dust mites and fine indoor particles. Symptoms can increase in bedrooms, carpets, and areas with soft furnishings or poor cleaning habits.",
        "causes": ["Dust mites", "Stored dust in fabrics", "Poor ventilation", "Cluttered indoor spaces"],
        "symptoms": ["Sneezing", "Coughing", "Itchy throat", "Watery eyes", "Morning congestion"],
        "precautions": [
            "Vacuum and wipe surfaces regularly.",
            "Wash bedding frequently.",
            "Reduce heavy fabric buildup if it traps dust.",
        ],
        "prevention": [
            "Use protective mattress and pillow covers.",
            "Keep sleeping spaces dry and clean.",
        ],
        "effects": [
            "Frequent nasal irritation",
            "Interrupted sleep",
            "Possible worsening of cough or wheeze",
        ],
        "recommendations": [
            "Make bedroom cleaning a priority.",
            "Use storage solutions that reduce dust buildup.",
        ],
        "home_care": [
            "Shake out cleaning cloths outside rather than indoors.",
            "Improve airflow in closed rooms.",
        ],
        "medical_help": "Speak to a doctor if dust symptoms keep returning, disturb sleep, or cause repeated breathing discomfort.",
        "treatment_awareness": "A doctor may suggest allergy management approaches if indoor triggers are repeatedly affecting daily life.",
    },
    "food-allergy": {
        "name": "Food Allergy",
        "image": "img/food-allergy.svg",
        "short_description": "Reaction to specific foods that may affect the skin, stomach, breathing, or whole body.",
        "full_explanation": "Food allergy happens when the immune system reacts to a food ingredient as if it were harmful. Reactions may appear quickly and can range from mild itching to severe emergencies.",
        "causes": ["Nuts", "Milk", "Eggs", "Shellfish", "Wheat or other trigger foods"],
        "symptoms": ["Itching", "Swelling", "Stomach pain", "Rash", "Vomiting", "Breathing trouble"],
        "precautions": [
            "Avoid known trigger foods completely.",
            "Read labels carefully before eating packaged food.",
            "Ask about ingredients when eating outside.",
        ],
        "prevention": [
            "Track past reactions clearly.",
            "Separate risky foods during food preparation.",
        ],
        "effects": [
            "Digestive distress",
            "Skin swelling or hives",
            "Emergency breathing reactions in severe cases",
        ],
        "recommendations": [
            "Choose simple meals with known ingredients.",
            "Keep trusted food options available at home.",
        ],
        "home_care": [
            "Stop eating the suspected trigger immediately.",
            "Monitor symptoms closely after accidental exposure.",
        ],
        "medical_help": "Seek urgent medical help immediately if there is throat swelling, faintness, severe vomiting, or breathing trouble.",
        "treatment_awareness": "Medical professionals may help identify triggers and prepare an emergency action plan if reactions are serious.",
    },
    "skin-allergy": {
        "name": "Skin Allergy",
        "image": "img/skin-allergy.svg",
        "short_description": "Skin irritation triggered by products, fabrics, chemicals, or environmental contact.",
        "full_explanation": "Skin allergy may appear after direct contact with irritants or allergens. It can cause discomfort, itching, or visible skin changes that interfere with daily comfort.",
        "causes": ["Soaps or detergents", "Cosmetics", "Fragrances", "Fabrics", "Chemicals"],
        "symptoms": ["Redness", "Itching", "Rash", "Burning", "Dry patches"],
        "precautions": [
            "Stop using newly introduced products.",
            "Avoid scratching the area.",
            "Keep skin clean and dry.",
        ],
        "prevention": [
            "Use gentle skin products when possible.",
            "Patch-test new items carefully.",
        ],
        "effects": [
            "Skin discomfort",
            "Sleep disturbance from itching",
            "Risk of worsening irritation if scratched often",
        ],
        "recommendations": [
            "Prefer loose, breathable fabrics.",
            "Limit contact with harsh cleaning products.",
        ],
        "home_care": [
            "Use simple, skin-friendly moisturizers if dryness is severe.",
            "Wash with lukewarm water instead of very hot water.",
        ],
        "medical_help": "Get medical attention if the rash spreads, becomes painful, or shows swelling or infection signs.",
        "treatment_awareness": "Doctors may help identify contact triggers and guide safe skin-care strategies.",
    },
    "mold-allergy": {
        "name": "Mold Allergy",
        "image": "img/mold-allergy.svg",
        "short_description": "Reaction to mold spores that grow in damp areas such as bathrooms, walls, kitchens, or poorly ventilated spaces.",
        "full_explanation": "Mold allergy often gets worse in humid or water-damaged spaces. Spores in the air can irritate the nose, throat, eyes, and breathing comfort.",
        "causes": ["Damp walls", "Bathrooms", "Leaky areas", "Poor ventilation", "Stored moisture"],
        "symptoms": ["Sneezing", "Coughing", "Eye irritation", "Musty-room discomfort", "Breathing sensitivity"],
        "precautions": [
            "Dry damp areas quickly.",
            "Clean visible mold carefully and safely.",
            "Reduce indoor moisture where possible.",
        ],
        "prevention": [
            "Fix leaks early.",
            "Keep kitchens and bathrooms ventilated.",
        ],
        "effects": [
            "Repeated indoor symptoms",
            "Worsening room discomfort",
            "Possible breathing irritation in sensitive people",
        ],
        "recommendations": [
            "Check walls, corners, and storage spaces for moisture problems.",
            "Use airflow and dryness strategies in problem areas.",
        ],
        "home_care": [
            "Avoid spending long periods in rooms with heavy musty smell.",
            "Clean and dry fabrics exposed to moisture.",
        ],
        "medical_help": "Seek medical support if symptoms repeatedly worsen in damp places or if breathing feels affected.",
        "treatment_awareness": "Medical advice can help separate mold sensitivity from other indoor allergy triggers.",
    },
    "drug-allergy": {
        "name": "Drug Allergy",
        "image": "img/drug-allergy.svg",
        "short_description": "Reaction to a medicine that may affect the skin, breathing, or overall body response.",
        "full_explanation": "Drug allergy happens when the immune system reacts to a medicine as though it were harmful. Reactions may appear as rash, swelling, or in rare cases serious emergency symptoms.",
        "causes": ["Specific prescription medicines", "Over-the-counter medicines", "Previous immune sensitivity to a drug"],
        "symptoms": ["Rash", "Itching", "Swelling", "Fever-like reaction", "Breathing trouble in severe cases"],
        "precautions": [
            "Do not continue a medicine that clearly caused an allergic reaction unless a doctor advises it.",
            "Write down the medicine name and reaction details.",
            "Inform healthcare providers about past medicine reactions.",
        ],
        "prevention": [
            "Keep a record of known medicine allergies.",
            "Double-check medicine names before reuse.",
        ],
        "effects": [
            "Skin reactions",
            "Delayed swelling or discomfort",
            "Serious whole-body reaction in severe cases",
        ],
        "recommendations": [
            "Bring allergy history to appointments.",
            "Use medicines only as directed by a healthcare professional.",
        ],
        "home_care": [
            "Stop the suspected medicine and seek medical advice promptly unless told otherwise.",
            "Watch for worsening swelling or breathing changes.",
        ],
        "medical_help": "Seek urgent medical help immediately if there is facial swelling, faintness, or breathing trouble after taking a medicine.",
        "treatment_awareness": "Doctors can help confirm the reaction history and identify safer medication options.",
    },
}


@guide_bp.route("/allergy-guide")
def allergy_guide():
    allergy_cards = []

    for slug, item in ALLERGY_GUIDE_DATA.items():
        allergy_cards.append(
            {
                "slug": slug,
                "name": item["name"],
                "image": item["image"],
                "description": item["short_description"],
            }
        )

    return render_template("allergy_guide.html", allergy_cards=allergy_cards)


@guide_bp.route("/allergy-guide/<slug>")
def allergy_detail(slug):
    allergy = ALLERGY_GUIDE_DATA.get(slug)
    if not allergy:
        abort(404)

    return render_template("allergy_detail.html", allergy=allergy)
