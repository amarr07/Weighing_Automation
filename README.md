# 🎯 Zone-Wise Survey Weighting Automation

A Streamlit web app that automates **RIM (Random Iterative Method) weighting** for survey data — with support for zone-wise (regional) weighting, multiple independent weight columns, and Excel/CSV export.

---

## 🚀 How to Run

```bash
streamlit run zone_weighing_app.py --server.port 8502
```

Then open your browser at: **http://localhost:8502**

---

## 📦 Requirements

Install dependencies before running:

```bash
pip install -r requirements.txt
```

**`requirements.txt` includes:**
- `streamlit` — UI framework
- `weightipy` — RIM weighting engine
- `pandas` — data manipulation
- `openpyxl` — Excel read/write support

---

## 📁 File Structure

```
Weighing_Automation/
├── zone_weighing_app.py     # Main Streamlit application
├── requirements.txt         # Python dependencies
└── README.md                # This file
```

---

## 🧭 Step-by-Step Usage

### Step 1 — Upload Your Data
- Upload a **CSV**, **XLSX**, or **XLS** file
- The app will display a preview and column summary

### Step 2 — Configure Zones (Optional)
- Select a **Zone column** (e.g., `Zone` with values like North / Central / South)
- If no zone column is selected, weighting is applied to the entire dataset

### Step 3 — Add Weight Columns
- Click **"+ Add Weight Column"**
- Give the weight column a name (e.g., `Weight_Vote`, `Weight_Gender`)
- Select one or more variables to weight on (e.g., `Gender`, `Vote_Choice`)
- Enter **target proportions** for each category:
  - **Zone-wise mode**: Enter separate targets per zone using tabs
  - **Non-zone mode**: Enter a single set of targets for the whole dataset
- Targets can be entered **manually** (number inputs) or as **JSON**
- Click **"✅ Add This Weight Column"** to save the step

> You can add multiple independent weight columns. Each is calculated independently from the original data.

### Step 4 — Apply Weighting & Export
- Click **"⚖️ Apply All Weighting"**
- The app runs RIM weighting for each configured step
- Download results as **CSV** or **Excel (XLSX)**

---

## 🗺️ Zone-Wise Weighting Example

Suppose your data has a `Zone` column with values `North`, `Central`, `South`, and you want to weight by vote share differently per zone:

| Zone    | LDF    | NDA    | UDF    | Others |
|---------|--------|--------|--------|--------|
| Central | 44.71% | 12.82% | 38.10% | 4.37%  |
| North   | 45.77% | 9.67%  | 42.44% | 2.12%  |
| South   | 45.41% | 15.80% | 37.17% | 1.62%  |

The app will:
1. Split the data by zone
2. Apply separate RIM weighting within each zone using the zone-specific targets
3. Merge the weights back into the full dataset

---

## ⚙️ How Weighting Works (Under the Hood)

The app uses **[weightipy](https://github.com/quantipy/weightipy)** — a Python RIM weighting library.

For each weight column:
```python
scheme = wp.scheme_from_dict(targets_dict)
weighted_df = wp.weight_dataframe(df_zone, scheme, weight_column="Weight_Name")
```

Weights are calculated per zone and merged back to preserve all original columns.

---

## 📝 Notes

- Target proportions **must sum to 100%** (the app validates this before applying)
- If RIM weighting does not converge within 1000 iterations, a warning is shown — weights are still saved
- Each weight column is **independent** — adding a second weight column does not depend on the first
- All original columns are preserved in the output file
