# Put RetainIQ on AWS

One Amazon Lightsail server runs everything: the website, the API with its models, PostgreSQL, and Caddy, which provides HTTPS. Emails go through Gmail, as on your own computer.

```
Browser --HTTPS--> Caddy --/api/v1--> API --> PostgreSQL
                         \--the rest--> Website
```

## What it costs

Checked on 23 December 2026. Prices are in US dollars, before tax.

- **The server:** [$12 a month](https://aws.amazon.com/lightsail/pricing) for 2 GB of memory. A stopped server still costs money. Only deleting it ends the cost.
- **New AWS customers** can choose the [Free plan](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/free-tier-plans.html): $100 of credit at the start, up to $100 more for trying services, and no charges. It ends after 6 months or when the credit is used up. AWS then closes the account, and deletes everything in it after 90 more days unless you upgrade.
- **People who already had an AWS account** don't get the Free plan or its credit, and pay from the first day.
- **Static IP:** free while it is attached to the server, $0.005 an hour otherwise.

## Steps

1. **Account:** sign up at https://aws.amazon.com/free and choose the **Free plan**. AWS may ask for a way to pay to check who you are. In India it accepts [UPI](https://aws.amazon.com/about-aws/whats-new/2026/04/aws-india-upi-scanandpay/) too.
2. **Budget alert:** open [Budgets](https://console.aws.amazon.com/costmanagement/home#/budgets), choose Create budget > Use a template > **Zero spend budget**, and enter your email. A budget only warns. It doesn't stop anything.
3. **Server:** in [Lightsail](https://lightsail.aws.amazon.com), choose Create instance, the Mumbai region, Linux/Unix, OS Only, **Ubuntu 24.04**, and the **$12** plan with 2 GB.
4. **Network:** open the server's Networking tab. Attach a static IP, and add an **HTTPS** rule to the IPv4 firewall. HTTP is there already.
5. **Name:** sign in at https://www.duckdns.org, add a name, enter the static IP as its current ip, and press update ip.
6. **Install:** on the server's Connect tab, choose Connect using SSH, and paste this line. It asks for the website's name, your Gmail address, a [Gmail app password](https://myaccount.google.com/apppasswords) and your Gemini key.

```bash
curl -fsSL https://raw.githubusercontent.com/Sumit0802-afk/retainIQ/main/infra/aws/setup.sh | sudo bash
```

The database starts empty. Create an account on the website, add files under Import data, and train the models there.

## Afterwards

| Command on the server | What it does |
| --- | --- |
| `sudo retainiq update` | Gets the newest code from GitHub and restarts. A push does not update the server by itself |
| `sudo retainiq logs` | Shows the latest messages from the API and Caddy |
| `sudo retainiq test-email` | Sends a test email and explains what went wrong |
| `sudo retainiq backup` | Saves the database in `/var/backups/retainiq`. This also happens every night and before each update, and copies are kept for 14 days |
| `sudo retainiq restore FILE` | Puts a saved copy back, in place of what is there now |
| `sudo retainiq setup` | Asks the questions again. Enter keeps an answer |

- **The answers** are only in `/opt/retainiq/infra/aws/.env` on the server.
- **The GitHub repository must stay public** for these commands, because the server downloads the code without a login.
- **Keep that file's `DATA_ENCRYPTION_KEY`** somewhere safe too. Without it, a restored database can't read authenticator app secrets.
- **Backup of the whole server:** the nightly copies are on the same server, so a lost server loses them too. Also create a snapshot on the server's Snapshots tab ($0.05 per GB a month). `docker compose down -v` deletes the database, so never add `-v`.
- **To stop all costs:** delete the server and its snapshots, and delete the static IP under Networking.
