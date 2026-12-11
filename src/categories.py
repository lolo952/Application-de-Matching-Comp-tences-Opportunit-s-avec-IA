"""Catégories de métiers : étiquettes pour le classifieur de CV.

Les offres du jeu de données ont 146 titres de poste. On les range à la main en 11 catégories
(étiquettes faites par l'équipe, à relire). Un titre inconnu va dans « Autre ».
"""

CATEGORIES = {
    "Informatique & Données": [
        "Back-End Developer", "Front-End Developer", "Front-End Engineer", "Java Developer",
        "Software Developer", "Software Engineer", "Software Architect", "Web Developer",
        "UI Developer", "Database Administrator", "Database Developer", "Data Analyst",
        "Data Engineer", "Data Scientist", "Software Tester", "QA Analyst", "QA Engineer",
        "Quality Assurance Analyst", "Systems Analyst", "Business Analyst"],
    "Réseaux & Systèmes": [
        "IT Administrator", "IT Manager", "IT Support Specialist", "Network Administrator",
        "Network Analyst", "Network Engineer", "Network Security Specialist",
        "Network Technician", "Systems Administrator", "Systems Engineer"],
    "Design & Création": [
        "Architect", "Architectural Designer", "Art Director", "Electrical Designer",
        "Graphic Designer", "Interior Designer", "Landscape Architect", "Landscape Designer",
        "Mechanical Designer", "Product Designer", "UX Researcher", "UX/UI Designer",
        "Web Designer", "Urban Planner"],
    "Marketing & Communication": [
        "Brand Ambassador", "Brand Manager", "Content Writer", "Copywriter",
        "Digital Marketing Specialist", "Email Marketing Specialist", "Event Coordinator",
        "Event Planner", "Market Analyst", "Market Research Analyst", "Marketing Analyst",
        "Marketing Coordinator", "Marketing Director", "Marketing Manager",
        "Marketing Specialist", "Public Relations Specialist", "SEM Specialist",
        "SEO Analyst", "SEO Specialist", "Social Media Coordinator", "Social Media Manager",
        "Technical Writer", "Wedding Planner"],
    "Finance & Comptabilité": [
        "Accountant", "Finance Manager", "Financial Advisor", "Financial Analyst",
        "Financial Controller", "Financial Planner", "Investment Advisor",
        "Investment Analyst", "Investment Banker", "Tax Consultant"],
    "Ressources humaines & Administration": [
        "Administrative Assistant", "Data Entry Clerk", "Executive Assistant", "HR Coordinator",
        "HR Generalist", "HR Manager", "Human Resources Manager", "Office Manager",
        "Personal Assistant", "Operations Manager"],
    "Ventes & Relation client": [
        "Account Director", "Account Executive", "Account Manager",
        "Business Development Manager", "Customer Service Manager",
        "Customer Service Representative", "Customer Success Manager",
        "Customer Support Specialist", "Key Account Manager",
        "Pharmaceutical Sales Representative", "Sales Associate", "Sales Consultant",
        "Sales Manager", "Sales Representative"],
    "Ingénierie & Industrie": [
        "Aerospace Engineer", "Chemical Analyst", "Chemical Engineer", "Civil Engineer",
        "Electrical Engineer", "Environmental Consultant", "Environmental Engineer",
        "Mechanical Engineer", "Process Engineer", "Research Analyst", "Research Scientist",
        "Structural Engineer"],
    "Santé, social & éducation": [
        "Art Teacher", "Dental Hygienist", "Family Nurse Practitioner", "Nurse Manager",
        "Nurse Practitioner", "Occupational Therapist", "Pediatrician", "Physical Therapist",
        "Physician Assistant", "Psychologist", "Registered Nurse", "Social Worker",
        "Speech Therapist", "Substance Abuse Counselor", "Teacher", "Veterinarian"],
    "Juridique": [
        "Family Lawyer", "Legal Advisor", "Legal Assistant", "Legal Counsel",
        "Litigation Attorney", "Paralegal", "Legal Secretary"],
    "Gestion de projet & Logistique": [
        "Inventory Analyst", "Procurement Coordinator", "Procurement Manager",
        "Procurement Specialist", "Project Coordinator", "Project Manager", "Product Manager",
        "Purchasing Agent", "Supply Chain Analyst", "Supply Chain Manager"],
}

AUTRE = "Autre"
CATEGORY_BY_TITLE = {t: c for c, titles in CATEGORIES.items() for t in titles}


def category_of(title):
    """Catégorie d'un titre de poste (ou « Autre » s'il n'est pas dans la liste)."""
    return CATEGORY_BY_TITLE.get(str(title).strip(), AUTRE)
