import copy
import json
import os
import re
import subprocess
from pathlib import Path

BASE = os.environ["BASE_SHA"]
JSON_PATH = os.environ["JSON_PATH"]
EXPECTED = os.environ["EXPECTED_JSON_BLOB_SHA"]

def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()

assert git("branch", "--show-current") == os.environ["GITHUB_REF_NAME"], "Unexpected branch"
subprocess.check_call(["git", "merge-base", "--is-ancestor", BASE, "HEAD"])
actual_blob = git("rev-parse", f"{BASE}:{JSON_PATH}")
assert actual_blob == EXPECTED, f"Baseline blob mismatch: {actual_blob}"

path = Path(JSON_PATH)
data = json.loads(path.read_text(encoding="utf-8"))
chars = data["characters"]
places = data["places"]
before_chars = copy.deepcopy(chars)
before_ids = [x.get("id_name") for x in chars]
before_places = copy.deepcopy(places)
assert len(chars) == 19622, f"Unexpected character count: {len(chars)}"
assert len(places) == 1375, f"Unexpected place count: {len(places)}"

def src(title, url, edition=None):
    obj = {"title": title, "url": url}
    if edition:
        obj["edition"] = edition
    return obj

def method(method_id, name, scope, mechanism, absolute, relative, repeatability, limits, confidence, sources):
    return {
        "method_id": method_id,
        "method_name": name,
        "effect_scope": scope,
        "mechanism": mechanism,
        "absolute_effect_estimate": absolute,
        "relative_effect_estimate": relative,
        "repeatability": repeatability,
        "conditions_and_limits": limits,
        "evidence_confidence": confidence,
        "recorded_examples": [],
        "sources": sources,
    }

methods = [
    method(
        "potion_of_longevity", "Potion of longevity", "age_reversal",
        "A consumable magical potion physically reduces the imbiber's biological age. This is an age rollback, not a guaranteed number of extra years lived.",
        {"min_years": 1, "max_years": 12, "metric": "years_removed_from_biological_age_per_full_dose", "basis": "AD&D 1e gives 1–12 years. The 2024 DMG variant gives 1d6+6, or 7–12 years; keep edition variants separate."},
        {"baseline_species_example": "Human", "baseline_average_years": 75, "min_percent_of_baseline_per_dose": 1.33, "max_percent_of_baseline_per_dose": 16.0, "total_lifespan_multiplier": None, "metric": "age_reversal_as_percent_of_human_average_per_dose", "basis": "A 1–12 year age rollback equals 1.33–16% of a 75-year human average; actual lifespan gained depends on subsequent survival."},
        {"ease": "moderate", "model": "repeatable_per_dose", "frequency_or_maintenance": "Each full potion is a separate application; no routine maintenance after ingestion.", "barriers": "Rare magical consumable; repeated use accumulates a chance of reversing earlier age reductions. AD&D 1e describes a 1% cumulative chance; 2024 DMG gives a 10% cumulative chance of instead aging 7–12 years."},
        ["Does not guarantee survival from violence, disease or other fatal causes.", "Do not combine edition-specific risk rules into one probability.", "The 2024 version has a minimum physical age of 13."],
        "high",
        [src("AD&D 1e Dungeon Masters Guide, Potion of Longevity", "https://1eonline.info/3dmg/longevity.htm", "AD&D 1e"), src("D&D Beyond, Potion of Longevity", "https://www.dndbeyond.com/magic-items/5359-potion-of-longevity", "2024 DMG")]
    ),
    method(
        "halaster_annual_youth_potion", "Halaster's youth potion and annual antidote", "age_halt",
        "A recurring potion regimen sustains youthful appearance and longevity, but the beneficiary must return for an annual antidote. The known account does not quantify the age rollback or the total lifespan extension.",
        {"min_years": None, "max_years": None, "metric": "years_of_youthful_condition_while_annual_antidote_regimen_is_maintained", "basis": "The biography records a centuries-long dependency but gives no exact start date, dose effect or biological age."},
        {"baseline_species_example": "Human", "baseline_average_years": 75, "min_percent_of_baseline": None, "max_percent_of_baseline": None, "total_lifespan_multiplier": None, "metric": "unquantified_age_suppression", "basis": "Antoine Baccha's life continued for centuries in the known account, but his birth and the potion's exact duration are undated."},
        {"ease": "very_difficult", "model": "periodic_maintenance", "frequency_or_maintenance": "Annual antidote required.", "barriers": "Dependence on Halaster's formula and supply; loss of access threatens the regimen. The source does not establish that the potion can be independently reproduced."},
        ["The potion is not an Astral refuge.", "Exact age-reversal amount and interruption consequences are not documented."],
        "high",
        [src("Forgotten Realms Wiki, Antoine Baccha", "https://forgottenrealms.fandom.com/wiki/Antoine_Baccha")]
    ),
    method(
        "portrait_of_longevity", "Portrait of longevity", "biological_lifespan_extension",
        "A unique enchanted portrait multiplies the subject's lifespan according to a percentile table. The item can be retouched using rare pigments; each new roll can help, fail, trap the soul, or stop aging.",
        {"min_years": 75, "max_years": 300, "metric": "additional_years_vs_a_75_year_human_average_on_successful_2x_to_5x_results", "basis": "For a Human baseline of 75 years, doubling through quintupling yields 150–375 total years, or +75 to +300 years. A separate 1% result stops aging entirely."},
        {"baseline_species_example": "Human", "baseline_average_years": 75, "min_percent_of_baseline": 100.0, "max_percent_of_baseline": 400.0, "total_lifespan_multiplier_min": 2.0, "total_lifespan_multiplier_max": 5.0, "metric": "additional_lifespan_as_percent_of_baseline_on_successful_roll", "basis": "Outcomes: 36–60 doubles, 61–80 triples, 81–95 quadruples, 96–99 quintuples, 00 halts aging. Rolls 01–20 trap the soul; 21–35 have no benefit."},
        {"ease": "very_difficult", "model": "reattempt_with_cumulative_risk", "frequency_or_maintenance": "One portrait per subject lifetime; it may be periodically retouched, with a new percentile roll each time.", "barriers": "Requires a master painter, enchanted canvas, powerful spells including wish and trap the soul, a costly diamond and special pigments made from the subject's blood and rare materials. Pigment creation can drain life from surrounding lands. Repeated decades add a cumulative alignment-shift risk."},
        ["Only successful results increase lifespan.", "20% of a roll traps the subject's soul; 15% gives no benefit and prevents retouching; each retouch can produce a new catastrophic or beneficial result.", "The special immortality result is rare and is not guaranteed."],
        "high",
        [src("Dungeon Magazine #10, Threshold of Evil", "https://www.scribd.com/document/471089540/Dungeon-Magazine-010-text"), src("Encyclopedia Magica, Volume 1, Portrait of Longevity", "https://files.spawningpool.net/docs/Vault2.0.-.TTRPG-Gamebooks/Dungeons%20%26%20Dragons%20%5Bmulti%5D/AD%26D%202nd%20Edition/Accessories/Encyclopedia%20Magica%20Volume%201.pdf#page=107", "AD&D 2e")]
    ),
    method(
        "life_force_siphoning", "Life-force siphoning", "life_force_absorption",
        "The user absorbs vitality from nearby or captured living creatures. The benefit can be continuous while a supply of living victims remains available; sources describe age/vigor transfer but do not quantify years per victim.",
        {"min_years": None, "max_years": None, "metric": "unquantified_biological_vitality_absorbed_from_living_targets", "basis": "Aglaraerose's aura drains life energy from nearby mammals; Aumvor fed on living-zombie servants. No source specifies years per target."},
        {"baseline_species_example": None, "baseline_average_years": None, "min_percent_of_baseline": None, "max_percent_of_baseline": None, "total_lifespan_multiplier": None, "metric": "unquantified_and_supply_dependent", "basis": "No defensible numeric multiplier per victim exists in the source material."},
        {"ease": "difficult", "model": "continuous_passive", "frequency_or_maintenance": "Can continue while suitable living creatures are within reach or available as victims.", "barriers": "Requires living targets and a functioning magical effect; concealment, access to victims and the user's ability to sustain the feeding arrangement are limiting factors."},
        ["Do not infer a fixed number of years gained per victim.", "A passive aura and deliberate feeding are different implementations of the same broad mechanism.", "Victims are harmed or age; this is not harmless rejuvenation."],
        "high",
        [src("Dragon Magazine #424, The Dragon That Never Died", "https://www.scribd.com/document/832624715/Dragon-Magazine-424-djvu"), src("Aumvor the Undying, Forgotten Realms Wiki", "https://forgottenrealms.fandom.com/wiki/Aumvor")]
    ),
    method(
        "life_force_absorption_weapon", "Weapon-mediated life-force absorption", "age_reversal",
        "A magical weapon accidentally transfers a shade's life force to its wielder. The documented instance reverses about a decade of apparent age and markedly slows subsequent aging.",
        {"min_years": 10, "max_years": 10, "metric": "years_of_age_reversal_in_the_documented_incident", "basis": "Artemis Entreri appeared to reverse age a full decade after absorbing a shade's life force; subsequent aging is described qualitatively as greatly slowed."},
        {"baseline_species_example": "Human", "baseline_average_years": 75, "min_percent_of_baseline": 13.33, "max_percent_of_baseline": 13.33, "total_lifespan_multiplier": None, "metric": "observed_age_reversal_as_percent_of_human_average", "basis": "Ten years is 13.33% of the 75-year human average; the later slowdown has no measured rate."},
        {"ease": "unique_or_nonrepeatable", "model": "one_time_transformation", "frequency_or_maintenance": "One accidental absorption is documented.", "barriers": "Requires a specific vampiric dagger and a shade's life force; no reliable repeat procedure or repeat outcome is documented."},
        ["The weapon's later aging-slowdown rate is unknown.", "Do not convert the apparent youthful age in 1484 into a precise added-lifespan total."],
        "high",
        [src("Artemis Entreri biography, Scabard", "https://www.scabard.com/pbs/campaign/4155406/character/6800295")]
    ),
    method(
        "shared_everlasting_life_gem", "Shared everlasting-life gem", "biological_lifespan_extension",
        "Akhlaur and Zalathorm developed a unique magical process that stored everlasting life in a red gem. The effect ended when the gem was destroyed in 1372 DR, killing both wizards.",
        {"min_years": None, "max_years": None, "metric": "unbounded_life_while_the_shared_gem_remains_intact; one_observed_user_lived_247_years", "basis": "The magic is described as everlasting, but the gem's destruction imposes a hard external end. Akhlaur's estimated lifespan was 247 years."},
        {"baseline_species_example": "Human", "baseline_average_years": 75, "min_percent_of_baseline": 229.3, "max_percent_of_baseline": None, "total_lifespan_multiplier_min": 3.29, "total_lifespan_multiplier_max": None, "metric": "observed_total_lifespan_vs_human_average_for_Akhlaur", "basis": "247 / 75 = 3.29; this observed value is not a maximum of the gem's intended effect."},
        {"ease": "unique_or_nonrepeatable", "model": "one_time_transformation", "frequency_or_maintenance": "One shared gem was created for the two wizards.", "barriers": "A unique high-level arcane discovery and shared magical anchor; destroying the gem ends the effect and kills its beneficiaries."},
        ["The database contains a populated Akhlaur record; the Zalathorm record is an unpopulated placeholder and is not assigned a fabricated character entry.", "Do not call the gem indestructible or its benefit literally unlimited after its destruction."],
        "high",
        [src("Empires of the Shining Sea, Akhlaur and Zalathorm chronology", "https://www.scribd.com/document/635871713/Empires-of-the-Shining-Sea-Advanced-Dungeons-Dragons-Forgotten-Realms-BOX-SET-PDFDrive")]
    ),
    method(
        "unspecified_arcane_life_extension", "Unspecified arcane lifespan extension", "biological_lifespan_extension",
        "A source explicitly attributes exceptional longevity to magic but does not identify a reproducible spell, potion or artifact. Keep character-specific estimates and never invent a shared technique.",
        {"min_years": None, "max_years": None, "metric": "unknown_without_a_named_mechanism", "basis": "The available sources describe magical extension but do not specify the operative method or dose."},
        {"baseline_species_example": "Human", "baseline_average_years": 75, "min_percent_of_baseline": None, "max_percent_of_baseline": None, "total_lifespan_multiplier": None, "metric": "character_specific_examples_only", "basis": "Akkabar el Shoon the Elder is documented at 137 years; Arkanuirr Tchallem was over 300 in 1372 DR. The mechanism and rate cannot be generalized."},
        {"ease": "unknown", "model": "unknown", "frequency_or_maintenance": "Sources do not explain whether the magic was continuous, repeated or maintained.", "barriers": "Requires personal magical power or access to high-level assistance; no method or components are specified."},
        ["Use as a classification for explicitly magical extension with unknown mechanics, not as a catch-all for every unusually old wizard.", "Blind's record only supports a suspected instance."],
        "moderate",
        [src("Empires of the Shining Sea, Arkanuirr Tchallem", "https://www.scribd.com/document/635871713/Empires-of-the-Shining-Sea-Advanced-Dungeons-Dragons-Forgotten-Realms-BOX-SET-PDFDrive"), src("Akkabar el Shoon the Elder, Forgotten Realms Wiki", "https://forgottenrealms.fandom.com/wiki/Akkabar_el_Shoon")]
    ),
    method(
        "weave_based_lifespan_extension", "Weave-based unnatural lifespan extension", "biological_lifespan_extension",
        "A dragon unnaturally extends its lifespan by manipulating the Weave. The source does not describe the exact spell, rate, cost or maintenance.",
        {"min_years": 200, "max_years": None, "metric": "minimum_observed_years_beyond_species_average", "basis": "Ahzalundelarr was already over 1,200 in 1492 DR against the database's 1,000-year dragon average; at least 200 years beyond that reference, with a broad estimated birth interval."},
        {"baseline_species_example": "Dragon (black)", "baseline_average_years": 1000, "min_percent_of_baseline": 20.0, "max_percent_of_baseline": None, "total_lifespan_multiplier_min": 1.2, "total_lifespan_multiplier_max": None, "metric": "minimum_observed_age_vs_species_average", "basis": "Age exceeds 1,200 years; the exact birth year is estimated, so this is a lower bound rather than a precise lifetime calculation."},
        {"ease": "very_difficult", "model": "unknown", "frequency_or_maintenance": "No maintenance schedule is provided.", "barriers": "Requires unusual magical mastery and direct Weave manipulation; the source gives no repeat recipe."},
        ["Do not reinterpret this as dracolichdom; the source explicitly says the dragon did not become a dracolich."],
        "moderate",
        [src("Ahzalundelarr, Forgotten Realms Wiki", "https://forgottenrealms.fandom.com/wiki/Ahzalundelarr")]
    ),
    method(
        "shade_template_lifespan", "Shade transformation and extended lifespan", "biological_lifespan_extension",
        "Transformation to the human-derived Shade template substantially lengthens the species lifespan. This is a changed template, not the baseline lifespan of all Humans.",
        {"min_years": 375, "max_years": 526, "metric": "increase_in_template_average_and_maximum_vs_human_baseline", "basis": "Human-derived Shade template: average 450 and maximum about 636, versus Human 75 average and 110 maximum. Average difference +375; maximum difference +526."},
        {"baseline_species_example": "Human", "baseline_average_years": 75, "min_percent_of_baseline": 500.0, "max_percent_of_baseline": 500.0, "total_lifespan_multiplier_min": 6.0, "total_lifespan_multiplier_max": 6.0, "metric": "shade_template_average_vs_original_human_average", "basis": "450 / 75 = 6.0. Shade maximum-age comparison is separate and must not be used as the average."},
        {"ease": "very_difficult", "model": "one_time_transformation", "frequency_or_maintenance": "One transformation; no recurring upkeep stated.", "barriers": "Requires rare Netherese/shadow transformation; the template is not an ordinary, readily repeatable potion or spell."},
        ["The character's base race remains the known original race; Shade is recorded as existence_modification.", "The 450-year average is the altered Shade template, not a revision to the Human baseline."],
        "moderate",
        [src("Races of Faerûn, Shade age categories (record-level source notes)", "https://forgottenrealms.fandom.com/wiki/Shade")]
    ),
    method(
        "seldarine_reverie_or_divine_communion", "Exceptional Seldarine reverie and communion", "biological_lifespan_extension",
        "An exceptional elf is described as over 1,200 years old and spending most of her time in deep reverie and communion with the Seldarine. The source links this practice to her unusual longevity but does not identify a reproducible spell.",
        {"min_years": 550, "max_years": None, "metric": "minimum_observed_age_beyond_elf_average", "basis": "Ahskahala Durothil exceeded 1,200 years in 1367 DR versus the Elf average of 650: at least +550 years beyond average."},
        {"baseline_species_example": "Elf", "baseline_average_years": 650, "min_percent_of_baseline": 84.6, "max_percent_of_baseline": None, "total_lifespan_multiplier_min": 1.85, "total_lifespan_multiplier_max": None, "metric": "minimum_observed_age_vs_elf_average", "basis": "Age >1,200 gives >1.846 times the 650-year average; this is an observed age lower bound, not a demonstrated maximum lifespan."},
        {"ease": "unique_or_nonrepeatable", "model": "continuous_passive", "frequency_or_maintenance": "Described as an ongoing contemplative state and communion.", "barriers": "The mechanism is not clearly isolated from exceptional elven/divine circumstances; there is no repeatable instruction."},
        ["The relationship between reverie and lifespan is a cautious inference from the biography, not a universally established Seldarine benefit."],
        "moderate",
        [src("Ahskahala Durothil, Forgotten Realms Wiki", "https://forgottenrealms.fandom.com/wiki/Ahskahala_Durothil")]
    ),
    method(
        "bara_divine_agelessness", "Bara divine agelessness", "age_halt",
        "Ubtao selects a bara guardian and grants a divine state in which the bara does not age while retaining that status. The effect is conditional, not universal immortality.",
        {"min_years": 425, "max_years": None, "metric": "minimum_observed_years_beyond_human_average_for_Alisanda", "basis": "Alisanda Rayburton appeared about 25–30 while over 500 years old. Against a 75-year Human average this is at least +425 years; the actual age is a lower bound."},
        {"baseline_species_example": "Human", "baseline_average_years": 75, "min_percent_of_baseline": 566.7, "max_percent_of_baseline": None, "total_lifespan_multiplier_min": 6.67, "total_lifespan_multiplier_max": None, "metric": "minimum_observed_age_vs_human_average", "basis": "Over 500 / 75 = more than 6.67. This is not a promise of immunity to violence or destruction."},
        {"ease": "unique_or_nonrepeatable", "model": "continuous_passive", "frequency_or_maintenance": "Active while the individual retains bara status.", "barriers": "Bara is a divinely selected group of seven guardians; status loss ends the age protection. It is not a purchasable or easily repeated spell."},
        ["Anzi is a Bara who died defending Mezro; no reliable age-at-death figure is established for an individual calculation.", "Bara agelessness does not prevent violent death."],
        "high",
        [src("The Code of the Harpers, Bara and Alisanda Rayburton", "https://dokumen.pub/the-code-of-the-harpers-adampd-fantasy-roleplaying-forgotten-realms-2nbsped-1560766441-9781560766445.html")]
    ),
    method(
        "mystra_choice_immortal_transformation", "Mystra's Choice immortal transformation", "divine_immortalizing_transformation",
        "Mystra transforms a former Human into a grell-like creature described as seemingly immortal, unable to age in the ordinary way and retaining its intellect and memories.",
        {"min_years": 917, "max_years": None, "metric": "estimated_years_since_578_transformation_without_ordinary_aging_as_of_1495", "basis": "Annath's transformation followed his Magister tenure ending around 576–578 DR. The approximate 917-year interval to 1495 is a projection from a late-sixth-century transformation, not a guarantee of absolute survival."},
        {"baseline_species_example": "Human", "baseline_average_years": 75, "elapsed_time_percent_of_average": 1222.7, "elapsed_time_multiplier_vs_average": 12.23, "metric": "elapsed_post_transformation_time_vs_human_average_not_total_lifespan", "basis": "About 917 elapsed years / 75; this is an elapsed-time comparison, not proof of added lifespan or a final lifespan multiplier."},
        {"ease": "unique_or_nonrepeatable", "model": "one_time_transformation", "frequency_or_maintenance": "One divine transformation.", "barriers": "The transformation is Mystra's unique divine judgment, not a repeatable spell available to mortals."},
        ["Described as seemingly immortal, not invulnerable; the entity can still suffer other forms of harm.", "Do not treat the transformed form as a new biological race for database identity."],
        "high",
        [src("Secrets of the Magister, Annath Sunfall and Mystra's Choice", "https://www.scribd.com/document/1059003609/ADnD-FOR13-Forgotten-Realms-Secrets-of-the-Magister-2nd-Edition-Revised")]
    ),
    method(
        "spellscar_age_halt", "Spellscar-induced aging halt", "age_halt",
        "The azure Spellplague fire left Aoth Fezim with a persistent spellscar and halted his biological aging from 1385 DR onward.",
        {"min_years": 110, "max_years": None, "metric": "calendar_years_without_biological_aging_from_1385_to_1495", "basis": "Aoth's spellscar is stated to have stopped aging in 1385. By the 1495 reference year this is approximately 110 elapsed years."},
        {"baseline_species_example": "Human", "baseline_average_years": 75, "min_percent_of_baseline": 146.7, "max_percent_of_baseline": None, "total_lifespan_multiplier_min": None, "total_lifespan_multiplier_max": None, "metric": "years_without_aging_as_percent_of_human_average", "basis": "110 / 75 = 146.7% of the standard Human average spent without biological aging; this is not a total lifespan multiplier."},
        {"ease": "unique_or_nonrepeatable", "model": "one_time_transformation", "frequency_or_maintenance": "Persistent passive spellscar effect after exposure.", "barriers": "Requires an extraordinary Spellplague exposure and an unusually favourable surviving spellscar; not a reproducible treatment."},
        ["The effect stops aging but does not make Aoth immune to violence, disease or all forms of magic.", "The documented source describes him as quasi-immortal, not absolutely immortal."],
        "high",
        [src("The Official Gen Con Blog, Meet the Writers: Chapter Five", "https://gencon.blog/2026/05/15/meet-the-writers-chapter-five/")]
    ),
    method(
        "ring_of_winter_age_halt", "Ring of Winter age suspension", "age_halt",
        "While worn, the Ring of Winter stops natural aging. The wearer does not accumulate the suspended age and does not catch up when the ring is removed.",
        {"min_years": None, "max_years": None, "metric": "years_without_natural_aging_while_worn", "basis": "The item description specifies a complete halt while worn, but Artus's continuous wear period is not precisely documented."},
        {"baseline_species_example": "Human", "baseline_average_years": 75, "min_percent_of_baseline": None, "max_percent_of_baseline": None, "total_lifespan_multiplier": None, "metric": "unbounded_age_halt_while_worn", "basis": "No fixed duration; each chronological year spent wearing it prevents a natural-aging year. Do not infer that mere possession equals continuous wear."},
        {"ease": "unique_or_nonrepeatable", "model": "continuous_passive", "frequency_or_maintenance": "Effect persists while the wearer keeps the sentient artifact attuned and wears it.", "barriers": "Unique sentient artifact; it seeks to influence the wearer and has dangerous behaviour. The effect does not protect against magical or supernatural aging."},
        ["Age does not catch up when removed.", "Possession for more than a century is documented for Artus, but continuous wearing over that entire span is not independently established."],
        "high",
        [src("Tomb of Annihilation, Ring of Winter; item text", "https://onyx5e.com/en/items/ring-of-winter/")]
    ),
    method(
        "lichdom_and_phylactery", "Lichdom and phylactery persistence", "post_mortem_persistence",
        "A mortal becomes undead through a high-cost necromantic transformation and stores its life force in a phylactery. The lich does not age naturally and can return after bodily destruction while its phylactery survives.",
        {"min_years": None, "max_years": None, "metric": "post_mortem_undead_persistence_while_phylactery_survives", "basis": "No fixed upper limit is defined while the phylactery remains intact; final destruction requires eliminating the phylactery or equivalent anchor."},
        {"baseline_species_example": None, "baseline_average_years": None, "min_percent_of_baseline": None, "max_percent_of_baseline": None, "total_lifespan_multiplier": None, "metric": "not_comparable_to_living_biological_lifespan", "basis": "Lichdom is post-mortem undeath, not a longer ordinary living lifespan."},
        {"ease": "very_difficult", "model": "one_time_transformation", "frequency_or_maintenance": "One transformation and a persistent phylactery.", "barriers": "3.5e SRD example: willing character, caster level 11 or higher, Craft Wondrous Item, 120,000 gp and 4,800 XP. Requirements vary by edition and setting; the phylactery is a critical vulnerability."},
        ["3.5e SRD states a lich whose phylactery is intact reappears 1d10 days after apparent death.", "Do not apply the 3.5e cost as a universal Forgotten Realms rule across every edition."],
        "high",
        [src("D&D 3.5 SRD, Lich", "https://www.35srd.com/monsters/monster-index/lich/", "3.5e")]
    ),
    method(
        "vampirism", "Vampirism", "post_mortem_persistence",
        "A deceased creature persists as a vampire or vampire spawn. Biological aging ends, but existence depends on undeath and vampire-specific needs and vulnerabilities.",
        {"min_years": None, "max_years": None, "metric": "post_mortem_undead_duration_until_final_destruction", "basis": "No finite biological lifespan applies; persistence is bounded by the vampire's destruction and setting-specific weaknesses."},
        {"baseline_species_example": None, "baseline_average_years": None, "min_percent_of_baseline": None, "max_percent_of_baseline": None, "total_lifespan_multiplier": None, "metric": "not_comparable_to_living_biological_lifespan", "basis": "Undead persistence is not an extension of a living body's natural lifespan."},
        {"ease": "conditional", "model": "conditional_repetition", "frequency_or_maintenance": "A vampire can create or spawn additional vampires under setting/edition-specific conditions.", "barriers": "Requires a death/undeath transformation; blood or other feeding requirements and vampire-specific vulnerabilities remain."},
        ["Vampire spawn may have different agency and power from full vampires.", "Do not assume every vampiric state has identical rules."],
        "high",
        [src("Forgotten Realms Wiki, Vampire", "https://forgottenrealms.fandom.com/wiki/Vampire")]
    ),
    method(
        "undead_spirit_persistence", "Ghostly and spiritual post-mortem persistence", "post_mortem_persistence",
        "A spirit, ghost, banshee, wight-like spiritual remnant, Weaveghost or magically bound echo continues after biological death. Persistence may depend on an anchor, unfinished business, a curse, a mythal, an item or divine power.",
        {"min_years": None, "max_years": None, "metric": "post_mortem_spirit_duration_until_release_or_destruction", "basis": "The database contains centuries-long and shorter ghostly continuations, but no universal duration or fixed upper limit."},
        {"baseline_species_example": None, "baseline_average_years": None, "min_percent_of_baseline": None, "max_percent_of_baseline": None, "total_lifespan_multiplier": None, "metric": "not_comparable_to_living_biological_lifespan", "basis": "This is survival after death, not a biological lifespan extension."},
        {"ease": "unique_or_nonrepeatable", "model": "post_mortem_continuity", "frequency_or_maintenance": "Usually begins after death and can persist while the anchor, curse or unfinished purpose remains.", "barriers": "Often tied to a place, item, mythal, divine binding, unfulfilled task or unresolved death; can end through release, exorcism, destruction or anchor failure."},
        ["Do not assume all ghosts have the same mechanics or are immortal.", "Record release or final destruction if explicitly stated."],
        "moderate",
        [src("Forgotten Realms Wiki, Ghost", "https://forgottenrealms.fandom.com/wiki/Ghost")]
    ),
    method(
        "corporeal_undead_persistence", "Corporeal undead persistence", "post_mortem_persistence",
        "A dead body is reanimated or preserved as a zombie, wight, mummy, curst, ghul-kin, drowned one or similar undead form. Natural biological aging is no longer the governing process.",
        {"min_years": None, "max_years": None, "metric": "post_mortem_undead_duration_until_destruction_or_ending_of_magic", "basis": "Duration varies by undead subtype, necromancy, curse, preservation and external destruction."},
        {"baseline_species_example": None, "baseline_average_years": None, "min_percent_of_baseline": None, "max_percent_of_baseline": None, "total_lifespan_multiplier": None, "metric": "not_comparable_to_living_biological_lifespan", "basis": "This is post-mortem persistence, not ordinary living longevity."},
        {"ease": "conditional", "model": "conditional_repetition", "frequency_or_maintenance": "Necromancers or curses may create multiple undead, but each creation requires a suitable corpse and specific magic.", "barriers": "Undead form may be mindless, dependent on a controller or curse, physically degradable, and destructible."},
        ["Do not imply all corporeal undead retain their former intelligence.", "Where the character was voluntarily mummified or intentionally transformed, preserve that specific mechanism."],
        "moderate",
        [src("Forgotten Realms Wiki, Undead", "https://forgottenrealms.fandom.com/wiki/Undead")]
    ),
    method(
        "spidersilk_mummy_preservation", "Voluntary spidersilk mummification", "post_mortem_persistence",
        "Azmaer Dhuurniv voluntarily mummified himself in spidersilk to preserve his form and continue as an undead guardian. The record establishes prolonged post-mortem guarding, not biological age extension.",
        {"min_years": 468, "max_years": None, "metric": "minimum_post_mortem_persistence_years_from_906_to_1375", "basis": "The source describes the mummification after the 906 DR retreat and his continued guarding in 1375 DR, an interval of at least 468–469 years depending on exact dates."},
        {"baseline_species_example": "Elf (Drow)", "baseline_average_years": 650, "min_percent_of_baseline": None, "max_percent_of_baseline": None, "total_lifespan_multiplier": None, "metric": "post_mortem_persistence_not_living_lifespan", "basis": "Do not compare this undead interval as if it were living biological age."},
        {"ease": "unique_or_nonrepeatable", "model": "one_time_transformation", "frequency_or_maintenance": "One voluntary preservation and transformation.", "barriers": "Requires special spidersilk preservation and undead transformation; the character becomes a mummy rather than a living drow."},
        ["Keep this as a distinct example but classify the outcome as undead persistence, not living immortality."],
        "high",
        [src("Azmaer Dhuurniv, Forgotten Realms Wiki", "https://forgottenrealms.fandom.com/wiki/Azmaer_Dhuurniv")]
    ),
    method(
        "petrification_temporal_suspension", "Petrification and temporal suspension", "temporal_suspension",
        "While petrified, a creature is transformed into an inanimate substance and ceases aging. This suspends biological aging while the condition persists; it does not restore youth or grant active life.",
        {"min_years": None, "max_years": None, "metric": "elapsed_years_in_petrified_stasis", "basis": "The rules establish that petrified creatures cease aging, but the database entries do not give a reliable duration of each petrification."},
        {"baseline_species_example": None, "baseline_average_years": None, "min_percent_of_baseline": None, "max_percent_of_baseline": None, "total_lifespan_multiplier": None, "metric": "not_comparable_without_a_known_stasis_interval", "basis": "The creature does not age while petrified; exact time saved requires start and end dates."},
        {"ease": "conditional", "model": "one_time_transformation", "frequency_or_maintenance": "Lasts for the duration of the petrified condition; ending the condition restores the creature.", "barriers": "The creature is incapacitated and vulnerable to damage; petrification is an immobilizing state, not a usable life-extension regimen."},
        ["Do not count suspended years in true_lifespan.", "Protection from petrification is not itself petrification or age suspension."],
        "high",
        [src("D&D Beyond, 2024 Rules Glossary, Petrified", "https://www.dndbeyond.com/sources/dnd/br-2024/rules-glossary")]
    ),
    method(
        "living_artifact_or_construct_continuity", "Consciousness preserved in an artifact or construct", "nonbiological_continuity",
        "A former living consciousness is transferred, fused or instantiated in a magical artifact/construct. Biological aging no longer measures the duration of that consciousness; persistence depends on the object or enchantment.",
        {"min_years": None, "max_years": None, "metric": "nonbiological_continuity_until_artifact_or_enchantment_is_destroyed", "basis": "Sources describe continued consciousness but do not quantify a finite natural lifespan."},
        {"baseline_species_example": None, "baseline_average_years": None, "min_percent_of_baseline": None, "max_percent_of_baseline": None, "total_lifespan_multiplier": None, "metric": "not_comparable_to_biological_lifespan", "basis": "The consciousness no longer ages as an ordinary biological organism."},
        {"ease": "very_difficult", "model": "one_time_transformation", "frequency_or_maintenance": "A single transference or fusion; no recurring maintenance is documented.", "barriers": "Requires unique magical transformation or artifact; destruction or corruption of the vessel may end the consciousness."},
        ["Legendary or disputed artifact-fusion stories must be marked low confidence.", "A construct created as a construct from the beginning is not a life-extension case."],
        "moderate",
        [src("Adriyana Voudsarr, Forgotten Realms Wiki", "https://forgottenrealms.fandom.com/wiki/Adriyana_Voudsarr"), src("Alair Nalabukhar, Forgotten Realms Wiki", "https://forgottenrealms.fandom.com/wiki/Alair_Nalabukhar")]
    ),
    method(
        "unaging_construct_death_ward", "Unaging magical construct with death ward", "nonbiological_continuity",
        "A magically created human-like construct was endowed with an unaging body and death-warded existence from its creation. This is not a treatment applied to an ordinary living Human.",
        {"min_years": 138, "max_years": None, "metric": "years_of_documented_construct_continuity_to_1495", "basis": "Alias was created in 1357 DR and is presumed to persist in 1495, an interval of about 138 years; biological lifespan is not applicable."},
        {"baseline_species_example": "Human (original template)", "baseline_average_years": 75, "min_percent_of_baseline": 84.0, "max_percent_of_baseline": None, "total_lifespan_multiplier_min": 1.84, "total_lifespan_multiplier_max": None, "metric": "elapsed_nonbiological_continuity_vs_human_average", "basis": "138 / 75 = 1.84. This compares elapsed existence only, not a living body's lifespan."},
        {"ease": "unique_or_nonrepeatable", "model": "one_time_transformation", "frequency_or_maintenance": "Protections were built into the construct at creation.", "barriers": "Requires specialized creator magic and soul/construct assembly; the exact process is not reproducible from the available biography."},
        ["The method describes Alias's artificial nature, not proof that all constructs are immortal."],
        "high",
        [src("Alias, Forgotten Realms Wiki", "https://forgottenrealms.fandom.com/wiki/Alias_(person)")]
    ),
    method(
        "reincarnation_new_body", "Reincarnation into a new body", "reincarnation",
        "After death, the person's soul is placed in a new body, which may have a different species and its own age. This can continue the story but does not by itself prove a longer total lifespan or age reset.",
        {"min_years": None, "max_years": None, "metric": "additional_years_not_calculable_without_the_new_body_age_and_later_lifespan", "basis": "Ardenor Crush's age when reincarnated into a hobgoblin body is not known."},
        {"baseline_species_example": None, "baseline_average_years": None, "min_percent_of_baseline": None, "max_percent_of_baseline": None, "total_lifespan_multiplier": None, "metric": "not_comparable_without_new_body_chronology", "basis": "The new body begins its own biological lifecycle, but the age at reincarnation and final death are not established."},
        {"ease": "very_difficult", "model": "one_time_transformation", "frequency_or_maintenance": "One soul transfer into a new body.", "barriers": "Requires a rare reincarnation effect or powerful magic; the new body's age and species matter."},
        ["Do not reset true_lifespan or infer an extension without exact body chronology."],
        "high",
        [src("Ardenor Crush, Forgotten Realms Wiki", "https://forgottenrealms.fandom.com/wiki/Ardenor_Crush")]
    ),
    method(
        "resurrection_without_age_reset", "Resurrection without proven age reset", "resurrection_without_age_reset",
        "A deceased character is returned to life through divine, magical, wish-based or mechanical intervention. Unless a source explicitly says otherwise, resurrection does not rewind biological age or prove a longer future lifespan.",
        {"min_years": None, "max_years": None, "metric": "years_of_post_resurrection_life_not_established_as_age_reversal", "basis": "The database documents resurrection events but does not establish that they reduce the age of the returned body."},
        {"baseline_species_example": None, "baseline_average_years": None, "min_percent_of_baseline": None, "max_percent_of_baseline": None, "total_lifespan_multiplier": None, "metric": "not_a_proven_lifespan_extension", "basis": "A second life may continue a biography but is not a lifespan multiplier without explicit age reset."},
        {"ease": "difficult", "model": "conditional_repetition", "frequency_or_maintenance": "May be repeated if a suitable spell, caster, components, soul and time window are available.", "barriers": "High-level magic, material costs, consent/soul conditions and setting-specific death-curse restrictions can apply."},
        ["Track the resurrection event separately from life extension.", "If a source explicitly restores youth or resets age, create or use a distinct age-reversal method."],
        "high",
        [src("D&D Beyond, Reincarnate spell", "https://www.dndbeyond.com/spells/2301-reincarnate")]
    ),
    method(
        "recurring_apparent_death_returns", "Unexplained recurring return from apparent death", "unknown",
        "A character repeatedly appears to die and then returns, but the source does not identify resurrection, reincarnation, curse, phylactery or another mechanism. Preserve the anomaly without assigning a cause.",
        {"min_years": None, "max_years": None, "metric": "unquantified_recurring_survival_anomaly", "basis": "Antholo Kraul's repeated apparent deaths have no established mechanism or total period of extended life."},
        {"baseline_species_example": "Human", "baseline_average_years": 75, "min_percent_of_baseline": None, "max_percent_of_baseline": None, "total_lifespan_multiplier": None, "metric": "unknown", "basis": "The recurrence does not establish a biological age effect."},
        {"ease": "unknown", "model": "unknown", "frequency_or_maintenance": "The pattern repeats in the story, but the means of recurrence are unexplained.", "barriers": "Do not label it a reproducible method until a source identifies the mechanism."},
        ["This is a low-confidence anomaly, not an established life-extension technique."],
        "low",
        [src("Antholo Kraul, Forgotten Realms Wiki", "https://forgottenrealms.fandom.com/wiki/Antholo_Kraul")]
    ),
    method(
        "phylactery_of_long_years", "Phylactery of Long Years", "biological_lifespan_extension",
        "A clerical phylactery slows the wearer's aging rate to 75% of normal for as long as it is worn. The effect also applies to magical aging.",
        {"min_years": 25, "max_years": None, "metric": "additional_calendar_years_for_a_75_year_human_average_if_worn_continuously_from_birth_to_death", "basis": "A 75-year biological aging quota takes 100 chronological years at 0.75 age-year per calendar year, adding 25 years. Actual benefit depends on the wearer's age when first worn and duration worn."},
        {"baseline_species_example": "Human", "baseline_average_years": 75, "min_percent_of_baseline": 33.3, "max_percent_of_baseline": None, "total_lifespan_multiplier_min": 1.333, "total_lifespan_multiplier_max": None, "metric": "calendar_lifespan_multiplier_if_worn_continuously", "basis": "1 / 0.75 = 1.333; an expected 75-year biological lifespan would span 100 calendar years if the phylactery were worn continuously. One in 20 devices is cursed to reverse the effect."},
        {"ease": "moderate", "model": "continuous_passive", "frequency_or_maintenance": "The wearer must be a cleric and keep the phylactery worn; removing it stops the benefit.", "barriers": "Requires access to a rare magic item. A 5% chance of the item being cursed means it works in reverse and accelerates aging instead of slowing it; the precise reverse rate is not separately stated."},
        ["Angar the Battlelover is documented wearing one in 1369 DR; his continuous wear from birth is not established.", "Do not confuse this clerical phylactery with a lich's soul-anchoring phylactery."],
        "high",
        [src("AD&D 1e Dungeon Masters Guide, Phylactery of Long Years", "https://1eonline.info/3dmg/mgi/poly.htm", "AD&D 1e")]
    ),
    method(
        "divine_lineage_immortality", "Immortality through divine parentage", "age_halt",
        "An inherited divine nature prevents ordinary aging and natural death. This is a lineage trait rather than a learned or repeatable treatment.",
        {"min_years": None, "max_years": None, "metric": "immortal_unless_killed; observed_age_lower_bound_for_alustriel_is_729_years_in_1491", "basis": "Alustriel was described as age 729 in 1491 and is explicitly called immortal due to Mystra's divine parentage. The maximum is not biologically limited but she can still be killed."},
        {"baseline_species_example": "Human", "baseline_average_years": 75, "observed_age_lower_bound_years": 729, "additional_years_vs_average_lower_bound": 654, "additional_percent_vs_average_lower_bound": 872.0, "observed_age_multiplier_lower_bound": 9.72, "metric": "observed_age_vs_human_average_not_a_final_lifespan", "basis": "729 / 75 = 9.72; the ratio measures an observed age lower bound, not a final lifespan because she is described as immortal."},
        {"ease": "unique_or_nonrepeatable", "model": "continuous_passive", "frequency_or_maintenance": "Inherited at birth; no maintenance or repeated action.", "barriers": "Requires divine parentage; cannot be acquired by ordinary mortals. Immortality does not equal invulnerability."},
        ["This applies to Alustriel as a specific divine child, not all Seven Sisters or all descendants of deities.", "The character's biological race field remains Human."],
        "high",
        [src("D&D Beyond, Who Are the Wizards Three in Vecna: Eve of Ruin? - Alustriel Silverhand", "https://www.dndbeyond.com/posts/1703-who-are-the-wizards-three-in-vecna-eve-of-ruin")]
    ),
    method(
        "bhaalspawn_divine_vitality", "Bhaalspawn divine vitality and longevity", "biological_lifespan_extension",
        "Divine heritage grants exceptional vitality and longevity beyond ordinary Human expectations. The individual record describes Abdel as youthful at age 135, but the effect is not stated to make all Bhaalspawn immortal.",
        {"min_years": 135, "max_years": 135, "metric": "observed_lifespan_to_death_for_abdel_adrian", "basis": "Abdel's estimated birth year 1347–1348 and explicit death in 1482 yield approximately 134–135 years; his record describes him as youthful at age 135 and attributes longevity to divine heritage."},
        {"baseline_species_example": "Human", "baseline_average_years": 75, "additional_years_vs_average": 60, "additional_percent_vs_average": 80.0, "total_lifespan_multiplier": 1.8, "metric": "observed_total_lifespan_vs_human_average", "basis": "Approximately 135 / 75 = 1.8. The exact birth interval makes the duration approximate; this is an individual result, not a species baseline."},
        {"ease": "unique_or_nonrepeatable", "model": "continuous_passive", "frequency_or_maintenance": "An inherited property of Bhaalspawn; no maintenance or training is required.", "barriers": "Depends on supernatural lineage; Abdel lost his original divine soul/active Bhaalspawn abilities in 1369, so the exact contribution of the trait to his later lifespan is uncertain."},
        ["The source attributes exceptional vitality and longevity to divine heritage but does not publish an exact mechanism.", "Do not extrapolate immortality from Abdel's case to every Bhaalspawn."],
        "moderate",
        [src("Abdel Adrian, Forgotten Realms Wiki", "https://forgottenrealms.fandom.com/wiki/Abdel_Adrian")]
    ),
    method(
        "torm_blessing_lifespan_extension", "Torm's blessing of longevity", "biological_lifespan_extension",
        "Torm bestows a divine blessing on his champion, preserving health and youthful vigor well beyond the ordinary Human lifespan.",
        {"min_years": 150, "max_years": None, "metric": "observed_age_at_least_150_while_healthy_and_youthful", "basis": "Arwyl Swan's Son celebrated his 150th birthday while still strong, healthy and youthful. The source attributes this to Torm's blessing; the exact further extension is not stated."},
        {"baseline_species_example": "Human", "baseline_average_years": 75, "observed_age_lower_bound_years": 150, "additional_years_vs_average_lower_bound": 75, "additional_percent_vs_average_lower_bound": 100.0, "observed_age_multiplier_lower_bound": 2.0, "metric": "observed_age_vs_human_average_not_a_final_lifespan", "basis": "150 / 75 = 2.0; this is a minimum observed age, not a known final lifespan or a guarantee of immunity to death."},
        {"ease": "unique_or_nonrepeatable", "model": "continuous_passive", "frequency_or_maintenance": "A divine blessing is maintained while Torm chooses to sustain it; no mortal maintenance procedure is described.", "barriers": "Requires being Torm's chosen champion and is granted by the deity, so it is not reproducible by ordinary clerical purchases or repeated casting."},
        ["The source proves longevity to age 150 and youthfulness, not a precise aging rate or absolute immortality."],
        "high",
        [src("Dragon Magazine #370, Riven Justice: The Mercykillers", "https://www.image.lundo.com/rpg/dnd/Magazines/Dragon%20%23370.pdf#page=17")]
    ),
    method(
        "infernal_pact_long_life", "Infernal contract granting long life", "biological_lifespan_extension",
        "A contract with an archdevil grants the signatories power, good health and long life in exchange for the souls of their children. The source gives no numerical age limit or exact biological mechanism.",
        {"min_years": None, "max_years": None, "metric": "unquantified_long_life_while_infernal_contract_effect_remains", "basis": "Waterdeep: Dragon Heist states that the contract grants long life and good health; neither the duration nor the exact age extension is specified."},
        {"baseline_species_example": "Human (Ammalia)", "baseline_average_years": 75, "min_percent_of_baseline": None, "max_percent_of_baseline": None, "total_lifespan_multiplier": None, "metric": "unquantified_contractual_longevity", "basis": "The deal is made in 1489 DR and does not provide a calculable total lifespan by 1495."},
        {"ease": "very_difficult", "model": "one_time_transformation", "frequency_or_maintenance": "A single infernal contract grants an ongoing benefit; no annual maintenance is specified.", "barriers": "Requires an individual bargain with Asmodeus and a terrible payment: the souls of the signatories' children. Contract provisions can include further costly conditions."},
        ["The source calls the benefit long life, not immortality or guaranteed agelessness.", "Ammalia and Victoro are both signatories; Victoro's database entry is a placeholder, so the method link is recorded without inventing biographical fields."],
        "high",
        [src("Waterdeep: Dragon Heist, Appendix B: Monsters and NPCs", "https://forge.ecrooks.net/codex/sources/WDH/13")]
    )
]

method_by_id = {m["method_id"]: m for m in methods}
assert len(method_by_id) == len(methods), "Duplicate method IDs"

def make_individual(absolute=None, relative=None):
    return {"absolute_effect_estimate": absolute or {}, "relative_effect_estimate": relative or {}}

def add_method(rec, method_id, application_status, confidence, individual=None, notes=""):
    assert method_id in method_by_id, f"Unknown method {method_id}"
    arr = rec.setdefault("life_extension_methods", [])
    if any(e.get("method_id") == method_id for e in arr):
        return
    arr.append({
        "method_id": method_id,
        "application_status": application_status,
        "evidence_confidence": confidence,
        "individual_effect_estimate": individual or make_individual(),
        "notes": notes,
    })

def by_id(id_name):
    found = [x for x in chars if x.get("id_name") == id_name]
    assert found, f"Missing required character {id_name}"
    return found

human75 = {"baseline_average_years": 75}
add_method(next(x for x in chars if x.get("id_name") == "Ahghairon"),
           "potion_of_longevity", "used", "high",
           make_individual(
               {"observed_total_lifespan_years": 336, "years_removed_from_biological_age_per_dose": None, "metric": "documented_total_lifespan", "basis": "Born 920 DR, died 1256 DR; biography explicitly attributes centuries of life to longevity potions."},
               {**human75, "additional_years_vs_average": 261, "additional_percent_vs_average": 348.0, "total_lifespan_multiplier": 4.48, "basis": "336 / 75 = 4.48."}),
           "Explicit potion use; the number of doses and the exact per-dose contribution are not recorded.")
add_method(next(x for x in chars if x.get("id_name") == "Arrabas_Snome"),
           "potion_of_longevity", "used", "high",
           make_individual(
               {"observed_total_lifespan_years": 114, "metric": "estimated_total_lifespan", "basis": "The record's birth/death reconstruction yields about 114 years; the specific dose schedule is not known."},
               {**human75, "additional_years_vs_average": 39, "additional_percent_vs_average": 52.0, "total_lifespan_multiplier": 1.52, "basis": "114 / 75 = 1.52."}),
           "The record attributes his exceptional longevity to longevity potions; exact dates remain estimates.")
add_method(next(x for x in chars if x.get("id_name") == "Baerauble_Etharr"),
           "potion_of_longevity", "used", "high",
           make_individual(
               {"observed_total_lifespan_years": 545, "metric": "record_estimated_total_lifespan", "basis": "The database estimates 545 years, but the potion attribution is a rumour rather than a confirmed mechanism."},
               {**human75, "additional_years_vs_average": 470, "additional_percent_vs_average": 626.7, "total_lifespan_multiplier": 7.27, "basis": "545 / 75 = 7.27; do not treat the potion as a proven cause."}),
           "Rumour attributes his extraordinary longevity to elven potions; he was frail by 376 DR and died in 429 DR.")
add_method(next(x for x in chars if x.get("id_name") == "Arghorst_Talandor"),
           "potion_of_longevity", "used", "high",
           make_individual(
               {"min_years": None, "max_years": None, "metric": "personal_age_effect_unknown", "basis": "He created or knew a recipe for longevity potions and sold it; his personal ingestion is not established."},
               {"baseline_average_years": None, "additional_years_vs_average": None, "additional_percent_vs_average": None, "total_lifespan_multiplier": None, "basis": "No reliable birth/death interval or personal effect is given."}),
           "The source says Arghorst created and used the recipe himself, then sold it to nonwizards. The exact doses and age rollback are not known.")
add_method(by_id("Antoine_Baccha")[0], "halaster_annual_youth_potion", "used", "high",
           make_individual(
               {"min_years": None, "max_years": None, "metric": "centuries_of_youthful_survival_while_annual_regimen_is_maintained", "basis": "The article says Halaster's potion required an annual antidote and that Antoine remained dependent over centuries; exact dates and age are not supplied."},
               {**human75, "additional_years_vs_average": None, "additional_percent_vs_average": None, "total_lifespan_multiplier": None, "basis": "No defensible total lifespan or starting age is known."}),
           "He depended on Halaster's yearly antidote; this is a maintained regimen, not simple lycanthropic longevity.")
add_method(by_id("Azurax_Silverhawk")[0], "portrait_of_longevity", "used", "high",
           make_individual(
               {"min_years": 75, "max_years": 300, "metric": "theoretical_additional_years_vs_75_year_human_average_on_successful_portrait_roll", "basis": "The portrait can double to quintuple lifespan; the 1% result stops aging. His precise portrait roll and exact age gained are not stated."},
               {**human75, "min_percent_of_baseline": 100.0, "max_percent_of_baseline": 400.0, "total_lifespan_multiplier_min": 2.0, "total_lifespan_multiplier_max": 5.0, "basis": "This is the item range, not a measured personal multiplier."}),
           "The biography explicitly states that Azurax extended his life with the portrait, pursued immortality and was a planewalker. The exact roll is unknown.")
add_method(by_id("Aglaraerose")[0], "life_force_siphoning", "used", "high",
           make_individual(
               {"min_years": None, "max_years": None, "metric": "continuous_vitality_absorption_from_nearby_living_creatures", "basis": "Dragon Magazine #424 says Oolaph's life-drain magic became continuously active inside Aglaraerose; no years-per-victim measure is given."},
               {"baseline_average_years": 950, "additional_years_vs_average": None, "additional_percent_vs_average": None, "total_lifespan_multiplier": None, "basis": "The ability is explicitly life-extending, but individual extra years cannot be calculated."}),
           "Her passive life-drain field absorbs vitality from nearby living creatures; repeatable while victims enter its range.")
add_method(by_id("Aumvor")[0], "life_force_siphoning", "used", "high",
           make_individual(
               {"observed_total_lifespan_years": 536, "metric": "estimated_biological_lifespan_before_lich_transformation", "basis": "The record estimates 536 years before lichdom and says he drained life from living-zombie servants and relatives; the birth range makes the total approximate."},
               {**human75, "additional_years_vs_average": 461, "additional_percent_vs_average": 614.7, "total_lifespan_multiplier": 7.15, "basis": "536 / 75 = 7.15; this is an estimated total including all pre-lich years, not a per-victim rate."}),
           "Life-force draining is recorded as his pre-lich longevity strategy; lichdom later provided a separate post-mortem continuation.")
add_method(by_id("Artemis_Entreri")[0], "life_force_absorption_weapon", "used", "high",
           make_individual(
               {"years_removed_from_biological_age": 10, "years_without_biological_aging": None, "metric": "one_observed_age_reversal_plus_unspecified_subsequent_slowing", "basis": "A shade's life force reversed about a decade of apparent age in 1364 DR; his aging then slowed considerably. In 1484 he still appeared about 40."},
               {**human75, "age_reversal_percent_of_average": 13.33, "additional_years_vs_average": None, "total_lifespan_multiplier": None, "basis": "Ten years reversed is 13.33% of the Human average; later aging rate is unquantified."}),
           "One accidental dagger-mediated life-force transfer is documented; no repeatable procedure is established.")
add_method(by_id("Akhlaur")[0], "shared_everlasting_life_gem", "used", "high",
           make_individual(
               {"observed_total_lifespan_years": 247, "metric": "estimated_total_biological_lifespan_until_gem_destroyed", "basis": "The record calculates about 247 years from the estimated birth range to the 1372 DR destruction of the red gem."},
               {**human75, "additional_years_vs_average": 172, "additional_percent_vs_average": 229.3, "total_lifespan_multiplier": 3.29, "basis": "247 / 75 = 3.29. The gem was described as granting everlasting life while intact; it was destroyed in 1372."}),
           "Akhlaur and Zalathorm shared a unique red-gem life-extension process. The Zalathorm record is an unpopulated placeholder, so only Akhlaur is linked here.")
add_method(by_id("Akkabar_Shoon_the_Elder")[0], "unspecified_arcane_life_extension", "used", "high",
           make_individual(
               {"observed_total_lifespan_years": 137, "metric": "documented_total_lifespan", "basis": "Born in -110 DR and died in 27 DR; the biography explicitly says magic allowed him to live to 137."},
               {**human75, "additional_years_vs_average": 62, "additional_percent_vs_average": 82.7, "total_lifespan_multiplier": 1.83, "basis": "137 / 75 = 1.83."}),
           "Magic allowed him to live to 137, but the source does not identify the technique.")
add_method(by_id("Arkanuirr_Tchallem")[0], "unspecified_arcane_life_extension", "used", "moderate",
           make_individual(
               {"min_years": 300, "max_years": None, "metric": "age_reached_by_1372_DR", "basis": "The source says he was over 300 years old in 1372 and had magically prolonged his life."},
               {**human75, "additional_years_vs_average": 225, "additional_percent_vs_average": 300.0, "total_lifespan_multiplier": 4.0, "basis": "At least 300 / 75 = 4.0; this is a lower bound and his natural death date is unknown."}),
           "The source explicitly confirms magical age extension but supplies no named ritual or maintenance details.")
add_method(by_id("Blind")[0], "unspecified_arcane_life_extension", "suspected", "low",
           make_individual(
               {"min_years": None, "max_years": None, "metric": "centuries_of_possible_magically_staved_aging", "basis": "The article describes him as ancient; database notes rely on general beholder lore that exceptionally cunning beholders can stave off aging magically."},
               {"baseline_average_years": 100, "additional_years_vs_average": None, "additional_percent_vs_average": None, "total_lifespan_multiplier": None, "basis": "Birth interval and individual method are uncertain."}),
           "The database suggests magical age-staving but does not identify an actual spell or artifact; retain as suspected.")
add_method(by_id("Ahzalundelarr")[0], "weave_based_lifespan_extension", "used", "moderate",
           make_individual(
               {"min_years": 200, "max_years": None, "metric": "minimum_age_beyond_black_dragon_average_by_1492", "basis": "More than 1,200 years old versus the 1,000-year average; source explicitly says unnatural Weave-based extension."},
               {"baseline_average_years": 1000, "additional_years_vs_average": 200, "additional_percent_vs_average": 20.0, "total_lifespan_multiplier": 1.2, "basis": "At least 1,200 / 1,000 = 1.2; actual age exceeds 1,200."}),
           "The source says he unnaturally extended his life through Weave manipulation without becoming a dracolich; the exact process is not described.")
add_method(by_id("Ahskahala_Durothil")[0], "seldarine_reverie_or_divine_communion", "suspected", "moderate",
           make_individual(
               {"min_years": 550, "max_years": None, "metric": "minimum_age_beyond_elf_average_by_1367", "basis": "She was over 1,200 in 1367; the standard Elf average is 650. Her extended reverie and communion with the Seldarine are linked to exceptional longevity, but no spell is named."},
               {"baseline_average_years": 650, "additional_years_vs_average": 550, "additional_percent_vs_average": 84.6, "total_lifespan_multiplier": 1.85, "basis": "At least 1,200 / 650 = 1.85."}),
           "The observed longevity is strong; causal attribution to reverie/communion remains an inference because the source does not specify a formal life-extension effect.")
add_method(by_id("Alisanda_Rayburton")[0], "bara_divine_agelessness", "used", "high",
           make_individual(
               {"min_years": 425, "max_years": None, "metric": "minimum_observed_years_beyond_human_average", "basis": "The source says she was over 500 years old while appearing about 25–30."},
               {**human75, "additional_years_vs_average": 425, "additional_percent_vs_average": 566.7, "total_lifespan_multiplier": 6.67, "basis": "More than 500 / 75 = more than 6.67."}),
           "Ubtao selected her as one of the bara; bara do not age while retaining the status.")
add_method(by_id("Artus_Cimber")[0], "bara_divine_agelessness", "used", "high",
           make_individual(
               {"min_years": None, "max_years": None, "metric": "age_protection_while_holding_bara_status", "basis": "Artus became a bara after passing Ubtao's test; the source does not quantify his age during the bara period."},
               {"baseline_average_years": 75, "additional_years_vs_average": None, "additional_percent_vs_average": None, "total_lifespan_multiplier": None, "basis": "The length of his bara tenure is not separately dated; the method's age halt is conditional on the status."}),
           "Artus became one of Ubtao's bara. This divine age-halt is separate from the Ring of Winter's artifact effect; do not double-count the same elapsed years.")
add_method(by_id("Anzi")[0], "bara_divine_agelessness", "former", "moderate",
           make_individual(
               {"min_years": None, "max_years": None, "metric": "age_protection_while_holding_bara_status", "basis": "Anzi is identified as a bara who died defending Mezro; a reliable age at death is not recorded."},
               {"baseline_average_years": 75, "additional_years_vs_average": None, "additional_percent_vs_average": None, "total_lifespan_multiplier": None, "basis": "No exact age or lifetime calculation is available."}),
           "The divine ageless status applied while Anzi was a bara; her death in battle demonstrates that agelessness did not prevent violent death.")
add_method(by_id("Annath_Sunfall")[0], "mystra_choice_immortal_transformation", "used", "high",
           make_individual(
               {"min_years": 917, "max_years": None, "metric": "estimated_elapsed_years_since_578_transformation_by_1495", "basis": "Mystra transformed him following his 544–578 DR Magister tenure; the interval to 1495 is about 917 years."},
               {**human75, "elapsed_years_since_transformation": 917, "elapsed_time_percent_of_average": 1222.7, "elapsed_time_multiplier_vs_average": 12.23, "metric": "elapsed_time_since_divine_transformation_only", "basis": "917 / 75 = 12.23; this is time since transformation, not a proven total lifespan or additional years gained."}),
           "Mystra's Choice changed his nature into a seemingly immortal grell-like creature. He remains vulnerable to harm and seeks release.")
add_method(by_id("Aoth_Fezim")[0], "spellscar_age_halt", "used", "high",
           make_individual(
               {"years_without_biological_aging": 110, "metric": "calendar_years_since_spellscar_in_1385_to_1495", "basis": "Aoth was caught in azure Spellplague fire in 1385 and is described as not having aged since."},
               {**human75, "years_without_biological_aging_percent_of_average": 146.7, "elapsed_age_at_1495_range": [140, 155], "additional_years_vs_average_at_reference_range": [65, 80], "basis": "Birth interval 1340–1355 yields age 140–155 in 1495; compared to a 75-year Human average, the reference-date difference is 65–80 years. The 110-year no-aging interval is a separate metric."}),
           "Permanent spellscar-induced arrest of aging is canon-supported; it is not immunity to violence.")
add_method(by_id("Artus_Cimber")[0], "ring_of_winter_age_halt", "used", "high",
           make_individual(
               {"min_years": None, "max_years": None, "metric": "natural_aging_stopped_while_ring_is_worn;_exact_continuous_wear_duration_unknown", "basis": "The Ring of Winter's Frozen Time property halts natural aging while worn; the source says Artus has possessed the artifact for more than a century, but continuous wear is not established."},
               {**human75, "additional_years_vs_average": None, "additional_percent_vs_average": None, "total_lifespan_multiplier": None, "basis": "Born in 1328 and seen in 1492, he was about 164; the portion of those years during which he continuously wore the ring is not known."}),
           "Do not count the ring's full possession period as proven wear time.")
add_method(by_id("Aglarel_Tanthul")[0], "shade_template_lifespan", "used", "moderate",
           make_individual(
               {"min_years": 375, "max_years": 526, "metric": "shade_template_increase_vs_human_average_and_maximum", "basis": "Human-derived Shade template: average 450 and maximum about 636, versus Human 75 average and 110 maximum."},
               {"baseline_average_years": 75, "additional_years_vs_average": 375, "additional_percent_vs_average": 500.0, "total_lifespan_multiplier": 6.0, "basis": "450 / 75 = 6.0; this is template potential, not a measured individual lifespan."}),
           "His Shade body already supplies a much longer life cycle; this is not Astral residence.")
add_method(by_id("Ajloon")[0], "shade_template_lifespan", "former", "moderate",
           make_individual(
               {"min_years": 375, "max_years": 526, "metric": "shade_template_increase_vs_human_average_and_maximum", "basis": "The database applies the human-derived Shade template average 450 and maximum about 636; Ajloon's own birth year is unknown."},
               {"baseline_average_years": 75, "additional_years_vs_average": 375, "additional_percent_vs_average": 500.0, "total_lifespan_multiplier": 6.0, "basis": "Template comparison only; his individual lifespan is not calculable."}),
           "His Shade form was documented in 1486; he was presumed lost in Thultanthar's 1487 destruction.")
add_method(by_id("Azmaer_Dhuurniv")[0], "spidersilk_mummy_preservation", "used", "high",
           make_individual(
               {"min_years": 468, "max_years": None, "metric": "minimum_post_mortem_persistence_from_906_to_1375", "basis": "He mummified himself after the 906 retreat and was still guarding the Fane of Lolth in 1375."},
               {"baseline_average_years": None, "additional_years_vs_average": None, "additional_percent_vs_average": None, "total_lifespan_multiplier": None, "metric": "post_mortem_persistence_not_living_lifespan", "basis": "The years are undead persistence after voluntary preservation, not a longer biological drow lifespan."}),
           "Voluntary self-mummification in spidersilk converted him to an undead guardian.")
add_method(by_id("Alias")[0], "unaging_construct_death_ward", "used", "high",
           make_individual(
               {"years_of_nonbiological_continuity_by_1495": 138, "metric": "elapsed_nonbiological_existence", "basis": "Created in 1357 DR and presumed to continue in 1495; she was constructed rather than biologically born."},
               {**human75, "elapsed_continuity_percent_of_baseline": 184.0, "elapsed_continuity_multiplier": 1.84, "basis": "138 / 75 = 1.84; this is an elapsed-time comparison, not a human biological lifespan."}),
           "Alias is a magically created, unaging and death-warded construct; this is not an applied life-extending treatment to a living Human.")
add_method(by_id("Adriyana_Voudsarr")[0], "living_artifact_or_construct_continuity", "used", "high",
           make_individual(
               {"min_years": None, "max_years": None, "metric": "consciousness_continuity_inside_sentient_artifact", "basis": "Mystra transformed Adriyana into a sentient magical artifact; no biological age or finite persistence interval is established."},
               {"baseline_average_years": None, "additional_years_vs_average": None, "additional_percent_vs_average": None, "total_lifespan_multiplier": None, "basis": "Nonbiological consciousness cannot be compared directly to a living species lifespan."}),
           "A divine transformation preserved consciousness in an artifact; persistence depends on the artifact's continued existence.")
add_method(by_id("Alair_Nalabukhar")[0], "living_artifact_or_construct_continuity", "suspected", "low",
           make_individual(
               {"min_years": None, "max_years": None, "metric": "legendary_orb_bound_consciousness", "basis": "The account is explicitly legendary and gives no dates or artifact durability."},
               {"baseline_average_years": None, "additional_years_vs_average": None, "additional_percent_vs_average": None, "total_lifespan_multiplier": None, "basis": "A legend does not establish measurable biological lifespan."}),
           "The merger with a sentient orb is described as legendary, not verified biography.")
add_method(by_id("Antholo_Kraul")[0], "recurring_apparent_death_returns", "suspected", "low",
           make_individual(
               {"min_years": None, "max_years": None, "metric": "repeated_apparent_death_returns_without_identified_mechanism", "basis": "The article describes recurring returns but does not establish resurrection, reincarnation or age reversal."},
               {"baseline_average_years": 75, "additional_years_vs_average": None, "additional_percent_vs_average": None, "total_lifespan_multiplier": None, "basis": "No biological age effect can be measured."}),
           "Preserve the anomaly as unexplained; do not convert it into a proven resurrection technique.")
add_method(by_id("Achen_Dell")[0], "petrification_temporal_suspension", "used", "high",
           make_individual(
               {"min_years": None, "max_years": None, "metric": "time_in_petrified_stasis_unknown", "basis": "The source says he was petrified and preserved as a statue; it does not establish the duration or restoration."},
               {"baseline_average_years": None, "additional_years_vs_average": None, "additional_percent_vs_average": None, "total_lifespan_multiplier": None, "metric": "temporal_suspension_not_added_lifespan", "basis": "No time interval is recorded."}),
           "He is an imprisoned statue; petrification ceases aging but does not constitute active life.")


add_method(by_id("Angar_the_Battlelover")[0], "phylactery_of_long_years", "used", "high",
           make_individual(
               {"aging_rate_while_worn": 0.75, "metric": "biological_age_years_per_calendar_year_while_worn", "basis": "The Phylactery of Long Years slows aging by one quarter while worn. Angar was recorded wearing one in 1369 DR; his continuous wear duration is not known."},
               {"baseline_average_years": 75, "theoretical_calendar_lifespan_if_worn_continuously": 100, "additional_years_vs_average": 25, "additional_percent_vs_average": 33.3, "total_lifespan_multiplier": 1.333, "basis": "At 0.75 biological years per calendar year, a 75-year biological aging quota takes 100 calendar years if worn continuously."}),
           "He is explicitly recorded wearing a Phylactery of Long Years in 1369 DR. The item must be worn and can be cursed; do not assume he wore it throughout his entire life.")
add_method(by_id("Alustriel_Silverhand")[0], "divine_lineage_immortality", "used", "high",
           make_individual(
               {"observed_age_lower_bound_years": 729, "metric": "age_in_1491_dr_according_to_character_source", "basis": "D&D Beyond describes her as age 729 in 1491 and explicitly immortal due to Mystra's divine parentage."},
               {"baseline_average_years": 75, "additional_years_vs_average_lower_bound": 654, "additional_percent_vs_average_lower_bound": 872.0, "observed_age_multiplier_lower_bound": 9.72, "basis": "729 / 75 = 9.72; an observed age ratio, not a final lifespan multiplier."}),
           "Immortality is inherited through Mystra's parentage; the base race Human is unchanged. The effect prevents ordinary natural death but not being killed.")
add_method(by_id("Abdel_Adrian")[0], "bhaalspawn_divine_vitality", "used", "moderate",
           make_individual(
               {"observed_total_lifespan_years": 135, "metric": "approximate_lifespan_until_1482_death", "basis": "Born 1347–1348 and killed in 1482; his character record says he was youthful at age 135 and attributes exceptional vitality and longevity to divine heritage."},
               {"baseline_average_years": 75, "additional_years_vs_average": 60, "additional_percent_vs_average": 80.0, "total_lifespan_multiplier": 1.8, "basis": "Approximate 135 / 75 = 1.8; this is an observed individual result."}),
           "His Bhaalspawn heritage is explicitly credited with exceptional vitality and longevity. The exact contribution after the divine soul was stripped in 1369 is uncertain; this does not imply all Bhaalspawn are immortal.")
add_method(by_id("Arwyl_Swan%27s_Son")[0], "torm_blessing_lifespan_extension", "used", "high",
           make_individual(
               {"observed_age_lower_bound_years": 150, "metric": "age_celebrated_while_youthful_and_healthy", "basis": "Dragon Magazine #370 says Arwyl celebrated his 150th birthday, remaining strong and youthful, and explicitly attributes his longevity to Torm's blessing."},
               {"baseline_average_years": 75, "additional_years_vs_average_lower_bound": 75, "additional_percent_of_baseline_lower_bound": 100.0, "observed_age_multiplier_lower_bound": 2.0, "basis": "150 / 75 = 2.0; observed age, not known final lifespan."}),
           "Torm's blessing preserved youthful vigor at age 150. It proves extended longevity but gives no exact maximum or immortality guarantee.")
add_method(by_id("Ammalia_Cassalanter")[0], "infernal_pact_long_life", "used", "high",
           make_individual(
               {"metric": "unquantified_long_life_from_1489_infernal_contract", "min_years": None, "max_years": None, "basis": "The 1489 Waterdeep: Dragon Heist bargain explicitly grants power, good health and long life, but the source provides no numerical lifespan."},
               {"baseline_average_years": 75, "additional_years_vs_average": None, "additional_percent_vs_average": None, "total_lifespan_multiplier": None, "basis": "Only six years of documented post-contract chronology have elapsed by 1495; total lifespan cannot be estimated."}),
           "Signatory to Asmodeus's contract. The long-life clause is explicit, but the effect is not stated to stop aging or grant immortality.")
add_method(by_id("Victoro_Cassalanter")[0], "infernal_pact_long_life", "used", "high",
           make_individual(
               {"metric": "unquantified_long_life_from_1489_infernal_contract", "min_years": None, "max_years": None, "basis": "Waterdeep: Dragon Heist explicitly says Ammalia and Victoro signed the contract granting long life and good health."},
               {"baseline_average_years": None, "additional_years_vs_average": None, "additional_percent_vs_average": None, "total_lifespan_multiplier": None, "basis": "Victoro's character row is only a placeholder and does not include a usable race-specific baseline."}),
           "The existing Victoro row is a placeholder. This adds only the documented contract benefit and does not fabricate other character fields.")

# Apply broad documented categories without collapsing historical duplicate records.
for rec in chars:
    mod = str(rec.get("existence_modification") or "").lower()
    if "petrif" in mod:
        add_method(rec, "petrification_temporal_suspension", "used", "high",
                   make_individual(
                       {"min_years": None, "max_years": None, "metric": "time_in_petrified_stasis_unknown", "basis": "The record explicitly states petrification; no reliable start/end interval is available."},
                       {"baseline_average_years": None, "additional_years_vs_average": None, "additional_percent_vs_average": None, "total_lifespan_multiplier": None, "metric": "temporal_suspension_not_added_lifespan", "basis": "Petrification ceases aging but is not added active life."}),
                   "The source records a petrified state. Exact suspension duration is not known.")
    if rec.get("status") == "undead":
        if re.search(r"lich|dracolich|demilich|banelich|illithilich|archlich|runescribed", mod) or rec.get("id_name") == "Azaltin_Ibn_Issad":
            method_id = "lichdom_and_phylactery"
        elif re.search(r"vampire|vampirism", mod):
            method_id = "vampirism"
        elif re.search(r"ghost|spirit|banshee|weaveghost|shadowstaff|keening|echo|soul fragment|spectral|apparition|incorporeal", mod):
            method_id = "undead_spirit_persistence"
        elif "mummy" in mod and rec.get("id_name") == "Azmaer_Dhuurniv":
            method_id = "spidersilk_mummy_preservation"
        else:
            method_id = "corporeal_undead_persistence"
        confidence = "low" if re.search(r"possible|presumed|unspecified|unknown", mod) else "high"
        add_method(rec, method_id, "used", confidence,
                   make_individual(
                       {"min_years": None, "max_years": None, "metric": "post_mortem_undead_persistence_duration_unknown", "basis": "This state is classified as continued existence after biological death; no uniform duration can be calculated."},
                       {"baseline_average_years": None, "additional_years_vs_average": None, "additional_percent_vs_average": None, "total_lifespan_multiplier": None, "metric": "not_comparable_to_living_biological_lifespan", "basis": "Undeath is not an extension of the living body's natural lifespan."}),
                   "Classified from the documented undead existence modification; persistence depends on the subtype's vulnerabilities and anchors.")
    if rec.get("was_ressurected") is True and rec.get("status") != "undead" and "reincarnat" not in mod:
        app = "former" if rec.get("status") in ("presumed_in_afterlife", "irreversibly_dead") else "used"
        avg = rec.get("avg_estimated_lifespan", {}).get("lifespan") if isinstance(rec.get("avg_estimated_lifespan"), dict) else None
        add_method(rec, "resurrection_without_age_reset", app, "high",
                   make_individual(
                       {"min_years": None, "max_years": None, "metric": "post_resurrection_life_duration_unknown; no_age_reset_documented", "basis": "The record confirms a return from death but does not state that biological age was reduced."},
                       {"baseline_average_years": avg if isinstance(avg, (int, float)) else None, "additional_years_vs_average": None, "additional_percent_vs_average": None, "total_lifespan_multiplier": None, "metric": "not_a_proven_lifespan_extension", "basis": "Resurrection itself does not prove age reversal or increased lifespan."}),
                   "A resurrection event is recorded. No age reset is inferred without explicit source evidence.")
    if rec.get("id_name") == "Ardenor_Crush":
        add_method(rec, "reincarnation_new_body", "used", "high",
                   make_individual(
                       {"min_years": None, "max_years": None, "metric": "new_hobgoblin_body_age_unknown", "basis": "The article says he was reincarnated into a hobgoblin body, but the body's biological age at transfer is unknown."},
                       {"baseline_average_years": None, "additional_years_vs_average": None, "additional_percent_vs_average": None, "total_lifespan_multiplier": None, "basis": "The new body's lifecycle cannot be compared without its age at reincarnation and later death."}),
                   "The soul continued in a new hobgoblin body after death; this does not prove a specific lifespan gain.")
    if rec.get("id_name") == "Adzerak":
        add_method(rec, "lichdom_and_phylactery", "former", "moderate",
                   make_individual(
                       {"min_years": None, "max_years": None, "metric": "historical_lichdom_duration_unknown", "basis": "The biography records a past lich state, but no reliable duration of that state is calculated here."},
                       {"baseline_average_years": None, "additional_years_vs_average": None, "additional_percent_vs_average": None, "total_lifespan_multiplier": None, "metric": "post_mortem_persistence_not_living_lifespan", "basis": "The lich state was later ended; it is not a current living lifespan."}),
                   "Historical lichdom is documented; this character's current state is no longer lich.")
    if rec.get("id_name") in ("Athis_Al-Din", "Awen"):
        add_method(rec, "undead_spirit_persistence", "former", "high",
                   make_individual(
                       {"min_years": None, "max_years": None, "metric": "ghostly_persistence_until_spirit_release", "basis": "Both records explicitly describe a former ghost whose spirit later found peace; the interval is not fully calculable."},
                       {"baseline_average_years": None, "additional_years_vs_average": None, "additional_percent_vs_average": None, "total_lifespan_multiplier": None, "metric": "post_mortem_persistence_not_living_lifespan", "basis": "This is a posthumous spiritual state."}),
                   "The ghostly continuation ended when the spirit was released; not a present undead state.")
    if rec.get("id_name") in ("Arval", "Arleon", "Ansur"):
        method_id = "undead_spirit_persistence" if rec.get("id_name") in ("Arval", "Ansur") else "corporeal_undead_persistence"
        add_method(rec, method_id, "former", "high",
                   make_individual(
                       {"min_years": None, "max_years": None, "metric": "temporary_post_mortem_reanimation_duration_unknown", "basis": "The narrative records a period of undead reanimation after death followed by defeat; no precise continuation interval is calculated."},
                       {"baseline_average_years": None, "additional_years_vs_average": None, "additional_percent_vs_average": None, "total_lifespan_multiplier": None, "metric": "post_mortem_persistence_not_living_lifespan", "basis": "This is a former undead phase, not biological longevity."}),
                   "Undead reanimation occurred after the original death and the reanimated form was later defeated.")

# Patch the three requested status changes and every dependent field.
target_specs = {
    "Azala": {
        "place_id": "Teziir_PImgg",
        "nearest_id": "Tower_in_Teziir_v0rFq",
        "place_name": "Teziir",
        "base_text": "The Tower in Teziir is the last-known Toril anchor. It is not a claim of physical presence in 1495 DR while presumed resident on the Astral Plane.",
        "general": "Azala is now classified as presumed_alive_in_astral as a deliberate low-confidence reconstruction. She was a Human Wizard 16 (also listed as Magic-user 11), maintained a research tower in Teziir, created magical items, and had Moonstars and local-government connections. These provide plausible means to arrange planar passage and survive beyond the ordinary Human lifespan, but no source directly records the journey or an explicit immortality project. The Teziir tower remains a Toril map anchor only, not an assertion of physical presence there in 1495 DR.",
        "astral": "Astral residence is selected as the most useful low-confidence explanation for Azala's continued existence beyond ordinary Human longevity. Her 16th-level wizardry, magical research, item creation, Moonstars affiliation and government connections make planar transport and protection plausible; her wealth is assessed as sufficient for assistance, though not independently quantified. Her personal motives are less explicit: independence, continued research and devotion to Mystra are compatible with preserving her life but do not prove an immortality quest. No Astral journey is directly attested, so this remains an analytical presumption rather than canon.",
        "spellplague": "Azala's survival of the Spellplague remains a moderate-confidence inference based on her high-level wizardry, magical research, Moonstars ties and local-government connections in Teziir. Her presumed Astral residence in 1495 does not prove where she was in 1385–1395; she may have departed before or after the crisis. No direct post-Spellplague sighting is claimed.",
        "afterlife": "Afterlife assignment is not applicable while Azala is presumed to remain in existence on the Astral Plane. Mystra is her explicit patron, but no afterlife destination or Outer Plane is assigned while the alive status remains."
    },
    "Armbraddon": {
        "place_id": "Iriaebor_WLspU",
        "nearest_id": "Iriaebor_WLspU",
        "place_name": "Iriaebor",
        "base_text": "Iriaebor is the last-known Toril geographic anchor from his mid-14th-century biography. It is not a claim of physical presence in 1495 DR while presumed resident on the Astral Plane.",
        "general": "Armbraddon is now classified as presumed_alive_in_astral as a speculative low-confidence reconstruction. The source identifies a Human Wizard 17 in Iriaebor in the mid-14th century and describes a reclusive but respected mage. His exceptional arcane level provides a credible means to acquire planar travel, protection or a long-term refuge; the record does not establish a personal immortality project, a planar journey, or the precise date of departure. The Iriaebor location remains a Toril map anchor only, not a claim of physical presence there in 1495 DR.",
        "astral": "Astral residence is selected as a bold low-confidence explanation for Armbraddon's continued existence beyond ordinary Human longevity. Wizard 17 implies exceptional magical capability and potential access to planar travel, defensive spells and resources, while his reclusive lifestyle is compatible with isolation. However, the article does not mention planar travel, fear of death, wealth, or an immortality project. His personal motives and access to a secure Astral refuge are therefore uncertain; the status is a reasoned hypothesis, not a canonical fact.",
        "spellplague": "Spellplague survival remains low confidence. Armbraddon's high-level wizardry could have enabled protection or departure to another plane before/around 1385 DR, but the source has no direct sighting in the 1385–1395 period. The current Astral status is a proposed explanation for later existence, not proof that he physically experienced the Spellplague on Toril.",
        "afterlife": "Afterlife assignment is not applicable while Armbraddon is presumed to persist on the Astral Plane. No final death or soul destination is established."
    },
    "Aylen_Attricus": {
        "place_id": "Tantras_oxljo",
        "nearest_id": "Tantras_oxljo",
        "place_name": "Tantras",
        "base_text": "Tantras and the historic Tower of Aylen Attricus are the last-known Toril geographic anchor. This is not a claim of physical presence in 1495 DR while presumed resident on the Astral Plane.",
        "general": "Aylen is now classified as presumed_alive_in_astral as a deliberately speculative, low-confidence reconstruction. The surviving biography calls him a powerful Human wizard and credits him with helping found Tantras and creating the Bell of Attricus, a city-scale protective artifact. This proves substantial magical skill and the ability to create complex defensive magic, but not a specific planar journey, immortality project or personal fortune. The Astral hypothesis is used to explain how such a Human might persist beyond ordinary longevity; it is not a canonical fact. Tantras remains a Toril map anchor only.",
        "astral": "Astral residence is selected as a low-confidence hypothesis. Aylen's powerful wizardry and creation of the Bell of Attricus—a powerful artifact capable of raising a protective shield around Tantras—show advanced arcane capability and access to major magical craft. This makes arranging planar transport and protection plausible, but the source does not document planewalking, a wish for immortality, wealth or a deliberate departure. The Astral explanation is an analytical reconstruction rather than a confirmed event.",
        "spellplague": "The previous presumed-death outcome is no longer compatible with the selected presumed Astral status. Spellplague outcome is changed to survived with low confidence: Aylen may have departed to the Astral Plane before or during the 1385–1395 crisis, or may have survived through magical protection. No direct evidence establishes his exact location or exposure, and survival is a consequence of the chosen status hypothesis rather than a canon-confirmed fact.",
        "afterlife": "Afterlife assignment is not applicable while Aylen is presumed to persist on the Astral Plane. No patron deity, personal faith or final death is established."
    }
}

place_ids = {p.get("id") for p in places}
for id_name, spec in target_specs.items():
    recs = by_id(id_name)
    assert len(recs) == 1, f"Expected exactly one target record for {id_name}, found {len(recs)}"
    rec = recs[0]
    assert rec.get("status") == "presumed_in_afterlife", f"Unexpected precondition for {id_name}: {rec.get('status')}"
    assert spec["place_id"] in place_ids and spec["nearest_id"] in place_ids, f"Missing place anchor for {id_name}"
    rec["status"] = "presumed_alive_in_astral"
    rec["death_year_min"] = None
    rec["death_year_max"] = None
    rec["death_date"] = None
    rec["death_cause"] = None
    rec["true_lifespan"] = None
    rec["last_presumed_alive_dr"] = 1495
    rec["afterlife_destination"] = None
    rec["afterlife_plane"] = None
    rec.setdefault("planes_visited", [])
    if "Astral Plane (presumed)" not in rec["planes_visited"]:
        rec["planes_visited"].append("Astral Plane (presumed)")
    rec["personal_base_location"] = {
        "base": spec["base_text"],
        "nearest_smallest_map_location": spec["nearest_id"]
    }
    rec["most_likely_location"] = {
        "location_name": spec["place_name"],
        "place_id": spec["place_id"]
    }
    rec["agent_notes"]["general"] = spec["general"]
    rec["agent_notes"]["deepdive_astral_arguments"] = spec["astral"]
    rec["agent_notes"]["deepdive_afterlife_arguments"] = spec["afterlife"]
    rec["agent_notes"]["deepdive_spellplague_arguments"] = spec["spellplague"]
    if id_name == "Aylen_Attricus":
        rec["spellplague_outcome"] = "survived"
        rec["spellplague_outcome_confidence"] = "low"

for m in methods:
    m["recorded_examples"] = []
examples_seen = set()
for rec in chars:
    for item in rec.get("life_extension_methods", []):
        mid = item["method_id"]
        key = (mid, rec.get("id_name"), rec.get("batch_id"))
        if key in examples_seen:
            continue
        examples_seen.add(key)
        method_by_id[mid]["recorded_examples"].append({
            "id_name": rec.get("id_name"),
            "batch_id": rec.get("batch_id"),
            "application_status": item["application_status"],
            "evidence_confidence": item["evidence_confidence"],
            "individual_effect_estimate": item["individual_effect_estimate"],
            "notes": item["notes"],
        })

catalog = {
    "schema_version": 1,
    "reference_year_dr": 1495,
    "baseline_policy": "Compare biological lifespan extension with the unchanged species-level avg_estimated_lifespan. Never rewrite a race baseline to fit one exceptional character. Age reversal, years without biological aging, temporal suspension and post-mortem persistence are separate metrics and must not be summed into true_lifespan.",
    "methods": methods,
    "excluded_or_unconfirmed_cases": [
        {"id_name": "Aganazzar", "reason": "The record estimates an exceptional 666-year Human lifespan, but no specific potion, artifact, divine effect or other mechanism is established. Treat as an unexplained longevity outlier; do not invent a method."},
        {"id_name": "Araevin_Teshurr", "reason": "Half-celestial eladrin transformation is documented, but the cited biography does not establish a numeric age-halt or lifespan multiplier. Do not infer one from the celestial template alone."},
        {"id_name": "Asheyron", "reason": "A protection-from-petrification amulet and rumours of repeated gorgon exposure are defensive measures, not petrification or an age-extension method."},
        {"id_name": "Avelyere", "reason": "She controlled a reincarnated individual (Ruqiah/Catti-brie); the reincarnation was not her own."},
        {"category": "Innate non-aging outsiders, celestials, fiends, primordials and constructs created as non-biological entities", "reason": "Their nature from inception is not a method applied to a formerly living character. Record an existence type where appropriate, but do not call it extended biological lifespan."},
        {"category": "Lycanthropy and ordinary regeneration", "reason": "Werewolf, wereboar, weretiger and regeneration traits do not automatically prove longer natural lifespan; only Antoine Baccha is linked to a separate youth-potion regimen."},
        {"category": "Astral Plane residence", "reason": "Explicitly excluded from this catalogue and handled by status/planes_visited under the Astral section of prompt.md."}
    ]
}
data["life_extension_methods_catalog"] = catalog

assert len(chars) == len(before_chars) and [x.get("id_name") for x in chars] == before_ids
assert places == before_places, "Places were unexpectedly modified"
assert len({m["method_id"] for m in catalog["methods"]}) == len(catalog["methods"])
valid_methods = {m["method_id"] for m in catalog["methods"]}
for rec in chars:
    for item in rec.get("life_extension_methods", []):
        assert item["method_id"] in valid_methods
    mids = [item["method_id"] for item in rec.get("life_extension_methods", [])]
    assert len(mids) == len(set(mids)), f"Duplicate method on {rec.get('id_name')}"
undead = [x for x in chars if x.get("status") == "undead"]
postmortem_methods = {"lichdom_and_phylactery","vampirism","undead_spirit_persistence","corporeal_undead_persistence","spidersilk_mummy_preservation"}
missing_undead = [x.get("id_name") for x in undead if not any(item["method_id"] in postmortem_methods for item in x.get("life_extension_methods", []))]
assert not missing_undead, f"Undead records missing post-mortem classification: {missing_undead}"
for id_name in target_specs:
    rec = by_id(id_name)[0]
    assert rec["status"] == "presumed_alive_in_astral"
    assert rec["death_year_min"] is None and rec["death_year_max"] is None and rec["death_cause"] is None and rec["true_lifespan"] is None
    assert rec["last_presumed_alive_dr"] == 1495
    assert rec["afterlife_destination"] is None and rec["afterlife_plane"] is None
    assert "Astral Plane (presumed)" in rec["planes_visited"]
    assert rec["personal_base_location"]["nearest_smallest_map_location"] in place_ids
    assert rec["most_likely_location"]["place_id"] in place_ids
    assert "presumed_alive_in_astral" in rec["status"]
    assert any(term in rec["agent_notes"]["deepdive_astral_arguments"].lower() for term in ("presumed", "hypothesis", "low-confidence", "speculative"))

print("METHOD_CATALOG", len(methods))
print("CHARACTERS_WITH_METHODS", sum(bool(x.get("life_extension_methods")) for x in chars))
print("CURRENT_UNDEAD", len(undead), "CLASSIFIED", len(undead)-len(missing_undead))
print("METHOD_COUNTS", json.dumps({m["method_id"]: len(m["recorded_examples"]) for m in methods if m["recorded_examples"]}, ensure_ascii=False, sort_keys=True))
print("VALIDATION JSON_PARSE=PASS REFERENCES=PASS TARGETS=PASS UNDEAD=PASS")
path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
