# Chinthapalli Maps backend

Accounts, saved places, road reports and live traffic for the phone app. Node.js and MongoDB.

## Put it online

**1. Database (MongoDB Atlas, free)**
1. Sign up at https://www.mongodb.com/atlas and create a free cluster. Choose Mumbai or Singapore.
2. Database Access: add a user with a password. Use only letters and numbers in the password.
3. Network Access: add `0.0.0.0/0` (allow from anywhere). Render's free plan has no fixed address of its own.
4. Connect > Drivers: copy the address that starts with `mongodb+srv://` and put your password in it.

**2. Code on GitHub**
The whole project folder is one repository. Render reads `render.yaml` in its top folder and uses only `backend`.

**3. Server (Render)**
1. Sign up at https://render.com with your GitHub account.
2. New > Blueprint > choose the repository.
3. Paste the MongoDB address as `MONGODB_URI`. (For live traffic from TomTom, add `TOMTOM_KEY` later under Environment. It is optional.)
4. When it says Live, open the `https://....onrender.com` address. You should see `{"ok":true,...}`.

**4. Phone app**
Put that https address in `mobile-app/server.json` (`{ "url": "https://....onrender.com" }`), rebuild the app and install it over the old one. The app never asks for the address. People who signed in before are registered on the server by themselves, without signing in again.

## The admin
The admin adds shops and other places while standing there, and everyone's app shows them within about 20 seconds.
1. Render > chinthapalli-maps > Environment > Add Environment Variable: `ADMIN_CODE`, with a secret code of at least 6 characters. Save.
2. In the app, sign in with `admin@example.com` and enter the code once. To use other addresses, set `ADMIN_EMAILS` (separated by commas).
3. Changing `ADMIN_CODE` signs every admin phone out. Do that if the code gets known.

Without the code the email opens nothing, because anyone can type an email address.

## Good to know
- A free Render server sleeps after 15 minutes without use and takes about a minute to wake. The map and directions do not depend on it.
- Never share the MongoDB address. Anyone who has it can read the accounts.
- There are no passwords. A person gives only their Gmail address, once. The server does not check that the address is really theirs, so Home and Work come back only on the same phone. Someone who types another person's address sees nothing private.
- Live traffic is kept in memory for 10 minutes and has no names in it. Use one server instance only.

## Try it on this computer
`npm install`, then `npm run dev`. It starts a throwaway MongoDB (large download the first time) and forgets everything when stopped. `npm test` runs the tests.
