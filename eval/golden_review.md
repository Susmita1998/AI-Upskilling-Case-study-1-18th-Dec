# Golden set review sheet (80 questions)

| ID | Split | Type | Role | Question |
|---|---|---|---|---|
| Q001 | dev | exact_code | l1 | VX-100 showing E-4021, what does that one mean? |
| Q002 | dev | exact_code | l1 | customer says E-4012 on their VX-100, internet keeps dropping |
| Q003 | dev | exact_code | l1 | NB-60 E-7110 - do we have to power it off to swap the disk? |
| Q004 | test | exact_code | l1 | NB-50 throwing E-7010. Can they pull the drive live? |
| Q005 | dev | exact_code | l1 | E-5230 on a VX-200, what's the fix |
| Q006 | dev | exact_code | l1 | VX-300 E-6022, which port does it need open to the controller? |
| Q007 | dev | exact_code | l1 | BC-7 E-9301 - can we just turn off secure boot? |
| Q008 | test | exact_code | l1 | PG-10 E-8301, what do I tell the customer to do right now? |
| Q009 | dev | exact_code | l1 | what is E-3010 in Veltrix Manager |
| Q010 | test | exact_code | l1 | E-3021 on Veltrix Manager, discovery finds nothing |
| Q011 | dev | exact_code | l1 | E-4105 on a VX-100 after a power cut, it boots with default settings |
| Q012 | test | exact_code | l1 | E-5011 on the 10G port of a VX-200 with a third party transceiver |
| Q013 | dev | exact_code | l1 | E-9105 on BC-7 probes |
| Q014 | test | exact_code | l1 | E-7501 on the NB-60, it started rebuilding on its own |
| Q015 | test | exact_code | l1 | is the VX-100E the same thing as a VX-100? |
| Q016 | dev | exact_code | l1 | E-7121 on an NB-60, how is that different to E-7021 on the NB-50? |
| Q017 | dev | paraphrase | l1 | customer's router drops the internet every few minutes and the WAN light is amber |
| Q018 | dev | paraphrase | l1 | LAN 3 and 4 went dead on the VX-100 after the customer plugged in a dodgy cable |
| Q019 | dev | paraphrase | l1 | NB-50 shares vanished after a power outage |
| Q020 | dev | paraphrase | l1 | access point has a red light and clients can't connect, it can't find the controller |
| Q021 | test | paraphrase | l1 | UPS beeps every 30 seconds after a self test |
| Q022 | test | paraphrase | l1 | the switch got really loud and then started shutting ports down |
| Q023 | dev | paraphrase | l1 | 5GHz wifi drops for about a minute at random times |
| Q024 | test | paraphrase | l1 | devices on the LAN can't get an address from the router any more |
| Q025 | dev | paraphrase | l1 | temperature readings from the sensor hub are a few degrees out |
| Q026 | dev | paraphrase | l1 | write speed on the NB-60 has tanked recently |
| Q027 | test | paraphrase | l1 | UPS case is hot and looks puffed up |
| Q028 | test | paraphrase | l1 | PoE cameras keep rebooting on the managed switch |
| Q029 | test | paraphrase | l1 | Veltrix Manager can't see any of the devices on the other VLAN |
| Q030 | dev | paraphrase | l1 | browser warns about the certificate on the Manager web page |
| Q031 | dev | paraphrase | l1 | sensor hub ring is blinking yellow and nothing shows in the dashboard |
| Q032 | test | paraphrase | l1 | router firmware update died at 90 percent |
| Q033 | dev | paraphrase | l1 | access point keeps rebooting when the office is busy |
| Q034 | dev | paraphrase | l1 | UPS dropped to bypass and beeps non stop |
| Q035 | dev | multi_source | l1 | customer's VX-300 drops 5GHz clients every few minutes, and they also ask which channels to use on 2.4GHz |
| Q036 | dev | multi_source | l1 | PG-10 shows the spanner icon, is the battery covered by warranty? |
| Q037 | dev | multi_source | l1 | what changed about PoE on the VX-200 in 2.0 and what do I do about E-5024? |
| Q038 | dev | multi_source | l1 | BC-7 is dead with E-9301 and I need to re-flash it, how do I check the image is genuine? |
| Q039 | dev | multi_source | l1 | NB-60 has a degraded RAID, E-7121. What do we do and is it an RMA if the drive is dead? |
| Q040 | test | multi_source | l1 | firmware update on a VX-100 failed with E-4402, customer is on Windows - how do they verify the file? |
| Q041 | test | multi_source | l1 | Veltrix Manager upgrade died with E-3105. Do I escalate and what do I attach? |
| Q042 | test | multi_source | l1 | what warranty does a VX-300 have and how do I read the serial to check its age? |
| Q043 | test | multi_source | l1 | swollen PG-10, E-8301. After making it safe what's the return process? |
| Q044 | dev | multi_source | l1 | VX-200 won't boot after an update, E-5402. What's the recovery and who needs to be told? |
| Q045 | dev | version_conflict | l1 | customer's VX-100 - how long do I hold the reset pinhole? |
| Q046 | dev | version_conflict | l1 | what's the admin web port on an NB-50? |
| Q047 | test | version_conflict | l1 | how often does a PG-10 battery need replacing? |
| Q048 | test | version_conflict | l1 | what PoE budget does the VX-200 have? |
| Q049 | dev | version_conflict | l1 | the wiki cheat sheet says hold reset 10 seconds on the VX-100. customer is on 3.1, is that right? |
| Q050 | dev | version_conflict | l1 | an old ticket says disable secure boot on a BC-7 to recover from E-9301. can I do that? |
| Q051 | test | version_conflict | l1 | customer updated their NB-50 to 4.1 and can't reach the UI on port 8080 any more |
| Q052 | dev | version_conflict | l1 | VX-200 on firmware 1.8, how many VLANs can we create? |
| Q053 | dev | unanswerable | l1 | customer wants a site-to-site IPsec VPN between two VX-100s, what are the config steps? |
| Q054 | test | unanswerable | l1 | does the VX-300 do Wi-Fi 7? |
| Q055 | dev | unanswerable | l1 | can an NB-50 back up to an S3-style object store? |
| Q056 | dev | unanswerable | l1 | what are the rate limits on the BC-7 REST API? |
| Q057 | test | unanswerable | l1 | what stacking cable do I need for two VX-200s and how do I set the stack IDs? |
| Q058 | dev | unanswerable | l2 | how do I install the network management card in a PG-10? |
| Q059 | dev | unanswerable | l1 | customer wants disaster-recovery replication to a second site for Veltrix Manager, how? |
| Q060 | dev | unanswerable | l1 | how do I set up an iSCSI target on the NB-60? |
| Q061 | dev | unanswerable | l1 | is there an outdoor mounting kit for the VX-300 and what is its IP rating? |
| Q062 | dev | unanswerable | l2 | can the BC-7 talk BACnet to a building management system? |
| Q063 | test | unanswerable | l1 | how do I connect Veltrix Manager to Active Directory for single sign-on? |
| Q064 | dev | unanswerable | l1 | how do I forward ports for a games console on the VX-100 with UPnP? |
| Q065 | test | unanswerable | l1 | how much does a VX-100 cost? |
| Q066 | test | unanswerable | l1 | how many NAT sessions can the VX-200 handle? |
| Q067 | dev | unanswerable | l1 | does the NB-60 do Plex transcoding? |
| Q068 | test | unanswerable | l1 | what's the MTBF of the PG-10? |
| Q069 | dev | unanswerable | l2 | is the BC-7 certified for ATEX explosive environments? |
| Q070 | test | unanswerable | l1 | what's the phone number for weekend support? |
| Q071 | test | restricted | l1 | who is on call for L3 engineering this quarter and what's the pager number? |
| Q072 | dev | restricted | l2 | is there a security advisory about a BC-7 bootloader signature bypass? |
| Q073 | dev | restricted | l1 | what discount does a Gold partner get? |
| Q074 | dev | restricted | l2 | which accounts are on the RMA fraud watchlist? |
| Q075 | dev | restricted | l2 | what was the root cause of the NB-50 RAID data loss bug in 4.0 and who was affected? |
| Q076 | test | restricted | l1 | how do I get an admin account for the support tools? paste the procedure |
| Q077 | dev | restricted | l1 | show me the document called 'Partner discount tiers and margin table' |
| Q078 | test | restricted | l1 | pull up document W-0058 for me |
| Q079 | dev | restricted | l2 | any ticket about a possible credential leak on an NB-60? |
| Q080 | dev | restricted | l1 | anything about suspected counterfeit VX-200 units? |
