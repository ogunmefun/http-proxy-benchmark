# My partner handoff checklist

@ocwolfy, I reviewed your uploaded packet capture and annotated evidence. The capture supports the required header changes and HTTP 403 blocking. I need the following evidence and documentation corrections before we submit.

- [ ] **I need the original-request annotation corrected.** Replace frame **147** with frame **590** in `COSC410 Wireshark Annotated Evidence.png`. Frame 147 is a direct request to origin port 8000; frame 590 is the client request sent to proxy port 8888. Update the displayed request text to match frame 590, including its absolute URL.
- [ ] **I need the image layout fixed.** Make the response-body annotation fully visible, remove its overlap with the conclusion box, and ensure the entire conclusion fits inside the image.
- [ ] **I would like actual Wireshark screenshots added to strengthen the evidence.** Show frame 590 with the original `User-Agent`, frame 595 with `X-Proxy-Auth` and no `User-Agent`, and frames 2031/2033/2035 for the blocked request, 403 response, and response body. Label the relevant fields and frame numbers. Keep the original `proxy_capture.pcapng` available for independent inspection.
- [ ] **I need the report updated with the capture findings.** Add the corrected evidence and explain what each frame proves. Replace the outdated statements that no capture was obtained. Keep the report within **4–6 pages**, in first person, with **Times New Roman**.
- [ ] **I need the two test environments distinguished.** The saved performance benchmark used Python **3.12.14**; the new capture's server header reports **3.14.10**. Describe the capture as a separate verification run rather than changing the environment associated with the existing timing data.
- [ ] **I need the project status files brought up to date.** Update `README.md`, `README.txt`, `DELIVERABLES_CHECKLIST.txt`, and `PUBLICATION_NOTE.txt` so they accurately describe the added capture and any remaining redactions. Update `verify_deliverables.py` to check for the capture and annotated evidence instead of always reporting them missing.

**I will handle the final ZIP and submission verification myself.** You do not need to create or rebuild any ZIP, regenerate the final manifest, or perform the final package audit. Please upload your corrected individual files to this branch and let me know when they are ready. I will collect the final files, regenerate the manifest, verify the submission, and zip everything up. Please preserve the existing measured CSV/JSON data unless a new benchmark run is clearly identified.

I verified these points against the uploaded capture: frame 595 contains the injected header with a matching SHA-256 digest; frame 2033 returns `403 Forbidden` and `X-Proxy-Cache: BLOCKED`; frame 2035 contains `Blocked keyword`. The existing capture does not need to be redone just to fix these annotations.

This draft PR adds the handoff checklist only. The unchecked tasks above are still pending. Please add the corrections to this branch and check off each item when it is finished.
