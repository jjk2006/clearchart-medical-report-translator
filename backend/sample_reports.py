"""Fictional, de-identified sample electronic medical reports for testing ClearChart."""

SAMPLE_REPORTS = [
    {
        "id": "annual-labs",
        "title": "Annual Wellness Lab Panel",
        "category": "Lab Panel",
        "badge": "CBC • CMP • Lipids • HbA1c",
        "description": "Routine yearly blood work showing slightly elevated blood sugar and LDL cholesterol with mostly reassuring results.",
        "date": "2026-12-10",
        "text": """CLINICAL LABORATORY REPORT
Patient: Sample Patient (Fictional) | Age: 44 | Sex: F | Fasting: Yes

HISTORY:
Annual preventive examination. Asymptomatic. Family hx of HTN and DM.

CHEMISTRY & METABOLIC PANEL (CMP):
Glucose, Fasting: 108 mg/dL (Ref: 70-99) H
BUN: 14 mg/dL (Ref: 7-20)
Creatinine: 0.78 mg/dL (Ref: 0.60-1.10)
eGFR: 92 mL/min/1.73m2 (Ref: >=60)
Sodium: 140 mmol/L (Ref: 136-145)
Potassium: 4.2 mmol/L (Ref: 3.5-5.1)
Chloride: 102 mmol/L (Ref: 98-107)
CO2 (Bicarbonate): 25 mmol/L (Ref: 22-29)
Calcium: 9.4 mg/dL (Ref: 8.6-10.2)
ALT: 24 U/L (Ref: 7-35)
AST: 21 U/L (Ref: 10-35)
Alkaline Phosphatase: 68 U/L (Ref: 40-129)
Total Bilirubin: 0.6 mg/dL (Ref: 0.2-1.2)
Albumin: 4.3 g/dL (Ref: 3.5-5.0)

GLYCEMIC CONTROL:
HbA1c: 5.9 % (Ref: 4.0-5.6) H

LIPID PANEL:
Total Cholesterol: 224 mg/dL (Ref: <200) H
LDL Cholesterol: 146 mg/dL (Ref: <100) H
HDL Cholesterol: 54 mg/dL (Ref: >=50)
Triglycerides: 120 mg/dL (Ref: <150)

COMPLETE BLOOD COUNT (CBC) & IRON:
WBC: 6.4 x10^3/uL (Ref: 4.5-11.0)
RBC: 4.35 x10^6/uL (Ref: 4.0-5.2)
Hemoglobin: 12.1 g/dL (Ref: 12.0-15.5)
Hematocrit: 36.8 % (Ref: 36.0-46.0)
MCV: 84.6 fL (Ref: 80.0-100.0)
Platelets: 248 x10^3/uL (Ref: 150-400)
Ferritin: 18 ng/mL (Ref: 20-200) L

THYROID & VITAMINS:
TSH: 2.1 uIU/mL (Ref: 0.4-4.0)
Vitamin D, 25-OH: 22 ng/mL (Ref: 30-100) L
Vitamin B12: 490 pg/mL (Ref: 200-900)

ASSESSMENT & PLAN:
1. Mild hyperglycemia and elevated HbA1c consistent with prediabetes range. Recommend dietary modification, regular aerobic activity, and repeat HbA1c in 6 months.
2. Hyperlipidemia (elevated LDL cholesterol). Discuss lifestyle changes and cardiovascular risk stratification at follow-up.
3. Mild vitamin D insufficiency and low-normal ferritin; consider oral supplementation PO QD after physician review.
4. Normal renal, hepatic, and thyroid function. CBC unremarkable.
""",
    },
    {
        "id": "chest-xray",
        "title": "Chest X-Ray Radiology Report",
        "category": "Radiology",
        "badge": "CXR • 2 Views",
        "description": "Jargon-heavy chest imaging report with terms like cardiomegaly, pleural effusion, and atelectasis.",
        "date": "2026-12-14",
        "text": """RADIOLOGY REPORT — CHEST (PA AND LATERAL)
Exam: CXR 2 Views | Indication: Mild dyspnea on exertion and non-productive cough x 2 weeks.

COMPARISON:
Prior chest radiograph from 18 months ago.

FINDINGS:
The cardiac silhouette demonstrates mild cardiomegaly, slightly increased compared to prior study. The mediastinum and hilar contours are unremarkable without evidence of lymphadenopathy.

The lungs demonstrate mild bibasilar atelectasis, left greater than right. Minimal bilateral pleural effusions are noted blunting the posterior costophrenic angles. No focal consolidation or definite pulmonary nodule is identified. No pneumothorax is seen.

Visualized osseous structures show mild degenerative changes of the thoracic spine without acute fracture. Soft tissues are unremarkable.

IMPRESSION:
1. Mild cardiomegaly with minimal bilateral pleural effusions and mild bibasilar atelectasis. Correlate clinically for volume overload or mild heart failure.
2. No acute focal consolidation, mass, or pneumothorax.
3. Mild thoracic spondylosis / degenerative changes, likely age-related.

PLAN / RECOMMENDATION:
Recommend clinical correlation with physical exam, BNP laboratory testing, and consideration of transthoracic echocardiogram if clinically indicated.
""",
    },
    {
        "id": "abdominal-us",
        "title": "Abdominal Ultrasound & Liver Panel",
        "category": "Ultrasound + Labs",
        "badge": "RUQ • LFTs",
        "description": "Upper abdominal ultrasound showing fatty liver, benign kidney cyst, and gallstones with mild liver enzyme changes.",
        "date": "2026-12-18",
        "text": """DIAGNOSTIC IMAGING & LAB REPORT
Exam: Complete Abdominal Ultrasound | Clinical Hx: Intermittent RUQ discomfort postprandial; elevated LFTs on screening.

FINDINGS:
Liver: Mild hepatomegaly measuring 17.8 cm in craniocaudal length. Diffuse increased echogenicity consistent with moderate hepatic steatosis. No focal hepatic mass or intrahepatic biliary ductal dilatation.

Gallbladder: Multiple small mobile echogenic foci with posterior acoustic shadowing consistent with cholelithiasis. No gallbladder wall thickening, pericholecystic fluid, or sonographic Murphy sign to suggest acute cholecystitis.

Common Bile Duct: Measures 4 mm, within normal limits.

Pancreas & Spleen: Visualized portions of the pancreas are unremarkable. Spleen is normal in size (10.5 cm).

Kidneys: Bilateral kidneys are normal in size and cortical echogenicity without hydronephrosis or nephrolithiasis. A simple, benign 1.6 cm cortical renal cyst is noted in the right mid-pole.

Aorta / IVC: Unremarkable. No ascites.

SELECTED LABORATORY RESULTS (LFTs):
ALT: 68 U/L (Ref: 7-35) H
AST: 49 U/L (Ref: 10-35) H
Alkaline Phosphatase: 94 U/L (Ref: 40-129)
Total Bilirubin: 0.9 mg/dL (Ref: 0.2-1.2)
Triglycerides: 215 mg/dL (Ref: <150) H

IMPRESSION:
1. Moderate hepatic steatosis with mild hepatomegaly and mild transaminitis (elevated ALT and AST).
2. Uncomplicated cholelithiasis without evidence of acute cholecystitis.
3. Simple benign right renal cyst requiring no dedicated follow-up.
4. No biliary obstruction or free fluid.
""",
    },
    {
        "id": "ed-discharge",
        "title": "Urgent Visit Discharge Summary",
        "category": "Discharge Note",
        "badge": "Vitals • Rx • Plan",
        "description": "Emergency/urgent care summary packed with medical abbreviations like PRN, BID, PO, GERD, and tachycardia.",
        "date": "2026-12-20",
        "text": """DISCHARGE SUMMARY — URGENT CARE / EMERGENCY DEPARTMENT
Chief Complaint: Substernal chest discomfort and palpitations x 3 hours.

VITALS:
BP: 132/84 mmHg
HR: 104 bpm (Ref: 60-100) H
RR: 16 breaths/min
SpO2: 99 % (Ref: 95-100)
Temp: 98.4 F

HISTORY:
Patient with hx of GERD and HTN presents with intermittent burning retrosternal discomfort worsening postprandial and when supine. Associated with mild anxiety and palpitations. Denies diaphoresis, syncope, or severe SOB.

LABS & DIAGNOSTICS:
Troponin I: 0.01 ng/mL (Ref: <0.04)
D-Dimer: 0.32 ug/mL (Ref: <0.50)
Potassium: 3.9 mmol/L (Ref: 3.5-5.1)
Magnesium: 2.0 mg/dL (Ref: 1.7-2.4)
EKG: Mild sinus tachycardia at 104 bpm; otherwise normal sinus rhythm without acute ischemic changes or ST-elevation.
CXR: Clear lung fields, no acute cardiopulmonary process.

ASSESSMENT:
Non-cardiac chest discomfort, most likely secondary to acute GERD exacerbation. Acute coronary syndrome and pulmonary embolism considered unlikely given normal serial troponin, negative D-dimer, and reassuring EKG. Mild sinus tachycardia resolved to 82 bpm prior to discharge.

MEDICATIONS:
- Omeprazole 20 mg PO QD before breakfast x 14 days
- Antacid suspension 15 mL PO PRN for heartburn (max QID)
- Continue Lisinopril 10 mg PO QD for HTN

DISCHARGE INSTRUCTIONS:
1. Follow up with PCP within 5-7 days for reassessment and repeat vitals.
2. Avoid spicy, acidic, or late-night meals; elevate head of bed when sleeping.
3. Return immediately / call emergency services for worsening chest pain radiating to arm or jaw, severe dyspnea, syncope, diaphoresis, or fever.
""",
    },
]
