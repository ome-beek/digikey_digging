import requests # to make http calls
import pandas as pd #to read and disect csv file
import time #to check the token expiry 

# === Digi-Key OAuth & API Details === contains all the auth ids we generated from the digikey production
CLIENT_ID = "urorwwejGrQrilniKGCDyVH6iTvp3kLdKGxVwxa7KVbOGo8V"
CLIENT_SECRET = "EA6zVIQpEPxGO7mXFvmPnxnUFB1Xd6gPYW2GXtqEBlZCU4gD1GGTPiiaYUmaKId7"
TOKEN_URL = "https://api.digikey.com/v1/oauth2/token" #endpoint to request for new token --available in api help page --
PRODUCT_DETAILS_URL = "https://api.digikey.com/products/v4/search/{mpn}/productdetails" # we place the manufacture part ID in the placeholder mpn


# === CSV Files ===
INPUT_CSV = "bom.csv"
OUTPUT_CSV = "bom_filled.csv"

# === Function to get access token ===
def get_new_access_token():
    data = {
        "grant_type": "client_credentials",
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "scope": "productData"
    }
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    resp = requests.post(TOKEN_URL, headers=headers, data=data)
    
    if resp.status_code != 200:
        print("Error fetching token:", resp.status_code, resp.text)
        return None
    
    token_json = resp.json()
    return token_json["access_token"], time.time() + token_json["expires_in"] - 30  # refresh 30 sec early

# === Function to fetch product details ===
def get_product_details(mpn, access_token):
    url = PRODUCT_DETAILS_URL.format(mpn=mpn)
    headers = {
        "Authorization": f"Bearer {access_token}",
        "X-DIGIKEY-Client-Id": CLIENT_ID,
        "Accept": "application/json"
    }
    resp = requests.get(url, headers=headers)
    
    if resp.status_code != 200:
        print(f"Error fetching {mpn}: {resp.status_code}")
        return {}
    
    data = resp.json().get("Product", {})
    params = data.get("Parameters", [])
    
    details = {
        "Quantity": data.get("QuantityAvailable", ""),
        "Manufacturer": data.get("Manufacturer", {}).get("Name", ""),
        "Detailed Description": data.get("Description", {}).get("DetailedDescription", ""),
        "Operating Temperature °C": ""
    }
    
    # Extract Operating Temperature
    for p in params:
        if p.get("ParameterText") == "Operating Temperature":
            details["Operating Temperature °C"] = p.get("ValueText", "")
            break
    return details

# === Main script ===
def main():
    df = pd.read_csv(INPUT_CSV, dtype=str)  # read everything as string to avoid dtype issues
    
    access_token, token_expiry = get_new_access_token()
    if not access_token:
        return
    
    for idx, row in df.iterrows():
        mpn = row["Manufacturer Part Number"].strip()
        
        # Refresh token if expired
        if time.time() > token_expiry:
            access_token, token_expiry = get_new_access_token()
            if not access_token:
                print("Failed to refresh token. Exiting...")
                break
        
        details = get_product_details(mpn, access_token)
        if not details:
            continue
        
        # Fill dataframe safely
        for key in ["Quantity", "Manufacturer", "Operating Temperature °C", "Detailed Description"]:
            df.at[idx, key] = details.get(key, "")
        
        print(f"Fetched details for {mpn}")
    
    # Save updated CSV
    df.to_csv(OUTPUT_CSV, index=False)
    print(f"\nUpdated CSV saved as {OUTPUT_CSV}")

if __name__ == "__main__":
    main()
