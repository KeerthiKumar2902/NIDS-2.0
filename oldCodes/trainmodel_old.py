import pandas as pd
import numpy as np
import seaborn as sns
import matplotlib.pyplot as plt
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report, confusion_matrix, accuracy_score
import joblib

# --- CONFIGURATION ---
DATASET_FILE = "final_dataset.csv"
MODEL_FILE = "nids_model.pkl"

def load_and_balance_data(filename):
    print("Loading dataset...")
    df = pd.read_csv(filename)
    
    # Check current counts
    print("Original Class Distribution:")
    print(df['Attack_Type'].value_counts())
    
    # Separate Classes
    df_normal = df[df['Attack_Type'] == 'Normal']
    df_dos = df[df['Attack_Type'] == 'DoS']
    df_scan = df[df['Attack_Type'] == 'Scanning']
    df_mitm = df[df['Attack_Type'] == 'MITM']
    
    # --- BALANCING STRATEGY ---
    # We aim for roughly 400-500 samples per class to match DoS size
    target_count = 500
    
    print(f"\nBalancing dataset to ~{target_count} rows per class...")

    # 1. UPSAMPLE Minority Classes (Normal & MITM)
    # We use replace=True to duplicate rows until we hit target_count
    df_normal_balanced = df_normal.sample(n=target_count, replace=True, random_state=42)
    df_mitm_balanced = df_mitm.sample(n=target_count, replace=True, random_state=42)
    
    # 2. DOWNSAMPLE Majority Class (Scanning)
    # We pick random rows up to target_count
    df_scan_balanced = df_scan.sample(n=target_count, replace=False, random_state=42)
    
    # 3. DoS is usually close enough, but let's cap it or upsample it to match
    if len(df_dos) > target_count:
        df_dos_balanced = df_dos.sample(n=target_count, replace=False, random_state=42)
    else:
        df_dos_balanced = df_dos.sample(n=target_count, replace=True, random_state=42)

    # Combine back together
    balanced_df = pd.concat([df_normal_balanced, df_dos_balanced, df_scan_balanced, df_mitm_balanced])
    
    # Shuffle the rows
    balanced_df = balanced_df.sample(frac=1, random_state=42).reset_index(drop=True)
    
    print("\nBalanced Class Distribution:")
    print(balanced_df['Attack_Type'].value_counts())
    
    return balanced_df

# --- MAIN TRAINING LOOP ---
if __name__ == "__main__":
    
    # 1. Load Data
    df = load_and_balance_data(DATASET_FILE)
    
    # 2. Prepare Features (X) and Labels (y)
    X = df.drop(['Label', 'Attack_Type'], axis=1) # Drop text labels
    y = df['Attack_Type'] # We want to predict the NAME of the attack
    
    # 3. Split Data (80% Train, 20% Test)
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
    
    # 4. Train Random Forest Model
    print("\nTraining Random Forest Model...")
    model = RandomForestClassifier(n_estimators=100, random_state=42)
    model.fit(X_train, y_train)
    
    # 5. Evaluate
    print("Evaluating Model...")
    y_pred = model.predict(X_test)
    
    acc = accuracy_score(y_test, y_pred)
    print(f"\n--- MODEL ACCURACY: {acc*100:.2f}% ---")
    
    print("\nClassification Report:")
    print(classification_report(y_test, y_pred))
    
    # 6. Save Model
    joblib.dump(model, MODEL_FILE)
    print(f"Model saved to {MODEL_FILE}")
    
    # 7. Generate Confusion Matrix (Visual Proof for your Report)
    plt.figure(figsize=(8,6))
    cm = confusion_matrix(y_test, y_pred)
    sns.heatmap(cm, annot=True, fmt='d', cmap='Blues', xticklabels=model.classes_, yticklabels=model.classes_)
    plt.xlabel('Predicted')
    plt.ylabel('Actual')
    plt.title('Confusion Matrix')
    plt.show()