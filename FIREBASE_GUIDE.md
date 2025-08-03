# How to Find Your Firebase App ID and Storage Bucket

## Finding Your Firebase Project Information

### 1. Firebase Project ID and Storage Bucket

1. **Go to Firebase Console**: https://console.firebase.google.com/
2. **Select your project** or create a new one if you haven't already

### 2. Finding the Project ID

**Method 1: From Project Settings**
1. Click the **gear icon (⚙️)** next to "Project Overview"
2. Select **"Project settings"**
3. In the **General** tab, you'll see:
   - **Project ID**: This is what you need for `FIREBASE_PROJECT_ID`
   - **Project name**: (This is just the display name)

**Method 2: From the URL**
- The URL in your browser will look like: `https://console.firebase.google.com/project/YOUR-PROJECT-ID/overview`
- The `YOUR-PROJECT-ID` part is your Firebase Project ID

### 3. Finding the Storage Bucket

**Method 1: From Storage Section**
1. In the left sidebar, click **"Storage"**
2. If Storage isn't set up yet:
   - Click **"Get started"**
   - Choose **"Start in test mode"**
   - Select your preferred location
3. Once in Storage, you'll see the bucket name at the top
   - It usually looks like: `your-project-id.appspot.com`
   - This is what you need for `FIREBASE_STORAGE_BUCKET`

**Method 2: From Project Settings**
1. Go to **Project Settings** (gear icon)
2. Scroll down to **"Your apps"** section
3. If you have a web app, the config will show:
   ```javascript
   const firebaseConfig = {
     apiKey: "...",
     authDomain: "your-project-id.firebaseapp.com",
     projectId: "your-project-id",
     storageBucket: "your-project-id.appspot.com",  // This is what you need
     messagingSenderId: "...",
     appId: "..."
   };
   ```

### 4. Example Configuration

If your project ID is `babelly-app-12345`, your `.env` file should look like:

```env
# Firebase Configuration
FIREBASE_PROJECT_ID=babelly-app-12345
FIREBASE_STORAGE_BUCKET=babelly-app-12345.appspot.com
FIREBASE_SERVICE_ACCOUNT_PATH=./firebase-service-account.json
```

### 5. Service Account Key (Important!)

1. Go to **Project Settings** → **Service accounts** tab
2. Click **"Generate new private key"**
3. Download the JSON file
4. Rename it to `firebase-service-account.json`
5. Place it in your project root directory (same level as `app.py`)

### 6. Quick Setup Checklist

- [ ] Project ID copied from Firebase Console
- [ ] Storage bucket name noted (usually `project-id.appspot.com`)
- [ ] Service account JSON file downloaded and renamed
- [ ] `.env` file updated with correct values
- [ ] `firebase-service-account.json` added to `.gitignore`

### 7. Common Issues

**Issue**: "Storage bucket not found"
- **Solution**: Make sure you've enabled Firebase Storage in the console
- Go to Storage → Get started if you haven't set it up

**Issue**: "Permission denied"
- **Solution**: Check your service account key file path
- Ensure the JSON file is in the correct location

**Issue**: "Project not found"
- **Solution**: Double-check the project ID spelling
- Make sure you're using the project ID, not the project name

### 8. Testing Your Configuration

After updating your `.env` file, you can test the connection by running:

```bash
python start.py
```

The startup script will validate your Firebase configuration and let you know if there are any issues.
