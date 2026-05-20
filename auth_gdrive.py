import os
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ['https://www.googleapis.com/auth/drive.file']
CLIENT_SECRET_FILE = 'client_secret_257005087039-lefo0b46pmvgaf02tjqdabnett7n8rnf.apps.googleusercontent.com.json'
TOKEN_FILE = 'token.json'

def main():
    print("Starting Google Drive Authentication Flow...")
    flow = InstalledAppFlow.from_client_secrets_file(
        CLIENT_SECRET_FILE, SCOPES)
    creds = flow.run_local_server(port=0)
    
    with open(TOKEN_FILE, 'w') as token:
        token.write(creds.to_json())
    
    print(f"\nSuccessfully authenticated! Credentials saved to {TOKEN_FILE}.")
    print("You can now generate QR codes in the web app and they will be backed up to your Google Drive.")

if __name__ == '__main__':
    main()
