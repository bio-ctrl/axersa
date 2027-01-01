# Axersa iOS HealthKit bridge

This directory contains the native HealthKit reader source for an iOS companion target. It is not a finished, signed iOS app: the repository currently contains a Python web server and has no Xcode project, Apple Developer signing team, provisioning profile, or HealthKit entitlement.

## Add it to an iOS app target

1. Create an iOS app target in Xcode and add `AxersaHealthKitBridge.swift`.
2. Add the **HealthKit** capability to the app target and enable the HealthKit entitlement.
3. Add these purpose strings to the app's `Info.plist`:

```xml
<key>NSHealthShareUsageDescription</key>
<string>Axersa reads health samples you choose to share so you can view them in your own signal timeline.</string>
```

4. Request read authorization only when the user chooses to connect Apple Health. The bridge asks for blood glucose, HRV (SDNN), resting heart rate, and sleep-analysis read access. It does not request write access.
5. Present the selected date window and the data types before starting export.
6. Pass the returned payloads through the app's authenticated API client to:
   - `POST /api/metabolic/glucose`
   - `POST /api/metabolic/biometrics`

Do not place the Axersa admin password, an admin session secret, provider client secrets, or the database encryption key in the iOS bundle. The authenticated mobile API/session flow must be designed for individual user accounts before distributing the app.

## Privacy and correctness notes

- HealthKit authorization is per data type and can be changed by the user in iOS Settings.
- Apple intentionally does not let apps reliably distinguish denied read permission from an empty result. Do not treat an empty result as evidence that the user denied access.
- The bridge reads and normalizes only. It does not write to HealthKit, provide medical advice, control therapy, or classify health status.
- All API uploads must be initiated by the user and must use an authenticated HTTPS connection.
- Build, signing, entitlement review, permission UX, and on-device tests remain to be completed in Xcode on an eligible Apple development environment.

Official docs: https://developer.apple.com/documentation/healthkit
