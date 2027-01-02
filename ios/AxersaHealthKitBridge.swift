import Foundation
import HealthKit

/// Reads explicitly authorized Apple Health samples and normalizes them for Axersa.
/// This is bridge source only; a signed iOS app and authenticated upload client are separate work.
@available(iOS 15.0, *)
public final class AxersaHealthKitBridge {
    private let store: HKHealthStore
    private let calendar: Calendar

    public init(store: HKHealthStore = HKHealthStore(), calendar: Calendar = .current) {
        self.store = store
        self.calendar = calendar
    }

    public struct GlucosePayload: Encodable {
        public let event_id: String
        public let subject_id: String
        public let timestamp: String
        public let glucose_mg_dl: Double
        public let source: String
    }

    public struct BiometricPayload: Encodable {
        public let subject_id: String
        public let summary_date: String
        public let hrv_ms: Double?
        public let resting_heart_rate_bpm: Double?
        public let sleep_minutes: Int?
        public let source: String
    }

    public struct ExportBatch {
        public let glucose: [GlucosePayload]
        public let biometrics: [BiometricPayload]
        public let sourceNotice: String
    }

    /// Ask only for the data types Axersa actually reads. No HealthKit write access is requested.
    public func requestReadAuthorization() async throws {
        guard HKHealthStore.isHealthDataAvailable() else {
            throw BridgeError.healthDataUnavailable
        }
        guard
            let glucose = HKObjectType.quantityType(forIdentifier: .bloodGlucose),
            let hrv = HKObjectType.quantityType(forIdentifier: .heartRateVariabilitySDNN),
            let restingHeartRate = HKObjectType.quantityType(forIdentifier: .restingHeartRate),
            let sleep = HKObjectType.categoryType(forIdentifier: .sleepAnalysis)
        else {
            throw BridgeError.requiredTypeUnavailable
        }
        let readTypes: Set<HKObjectType> = [glucose, hrv, restingHeartRate, sleep]
        try await store.requestAuthorization(toShare: [], read: readTypes)
    }

    /// Read a user-selected historical window. Empty samples are not interpreted as a denial;
    /// HealthKit deliberately does not reveal whether read permission was denied.
    public func export(
        subjectID: String,
        from start: Date,
        through end: Date
    ) async throws -> ExportBatch {
        guard !subjectID.isEmpty, subjectID.count <= 80 else {
            throw BridgeError.invalidSubjectID
        }
        guard start <= end else {
            throw BridgeError.invalidDateRange
        }

        guard
            let glucoseType = HKObjectType.quantityType(forIdentifier: .bloodGlucose),
            let hrvType = HKObjectType.quantityType(forIdentifier: .heartRateVariabilitySDNN),
            let restingType = HKObjectType.quantityType(forIdentifier: .restingHeartRate),
            let sleepType = HKObjectType.categoryType(forIdentifier: .sleepAnalysis)
        else {
            throw BridgeError.requiredTypeUnavailable
        }

        async let glucoseSamples: [HKQuantitySample] = query(
            type: glucoseType, from: start, through: end
        )
        async let hrvSamples: [HKQuantitySample] = query(
            type: hrvType, from: start, through: end
        )
        async let restingSamples: [HKQuantitySample] = query(
            type: restingType, from: start, through: end
        )
        async let sleepSamples: [HKCategorySample] = query(
            type: sleepType, from: start, through: end
        )

        let glucoseRows = try await glucoseSamples
        let glucose = glucoseRows.map { sample in
            GlucosePayload(
                event_id: "healthkit-" + sample.uuid.uuidString.lowercased(),
                subject_id: subjectID,
                timestamp: ISO8601DateFormatter().string(from: sample.startDate),
                glucose_mg_dl: sample.quantity.doubleValue(for: HKUnit(from: "mg/dL")),
                source: "apple_healthkit"
            )
        }

        let hrvByDay = Dictionary(grouping: try await hrvSamples) {
            calendar.startOfDay(for: $0.endDate)
        }
        let restingByDay = Dictionary(grouping: try await restingSamples) {
            calendar.startOfDay(for: $0.endDate)
        }
        let sleepByDay = Dictionary(grouping: try await sleepSamples) {
            calendar.startOfDay(for: $0.endDate)
        }

        let days = Set(hrvByDay.keys).union(restingByDay.keys).union(sleepByDay.keys)
        let summaries = days.sorted().compactMap { day -> BiometricPayload? in
            let hrvValues = (hrvByDay[day] ?? []).map {
                $0.quantity.doubleValue(for: HKUnit.secondUnit(with: .milli))
            }
            let restingValues = (restingByDay[day] ?? []).map {
                $0.quantity.doubleValue(for: HKUnit.count().unitDivided(by: .minute()))
            }
            let sleepSeconds = (sleepByDay[day] ?? [])
                .filter { $0.value != HKCategoryValueSleepAnalysis.inBed &&
                          $0.value != HKCategoryValueSleepAnalysis.awake }
                .reduce(0.0) { $0 + $1.endDate.timeIntervalSince($1.startDate) }

            let hrv = hrvValues.isEmpty ? nil : hrvValues.reduce(0, +) / Double(hrvValues.count)
            let resting = restingValues.isEmpty ? nil : restingValues.reduce(0, +) / Double(restingValues.count)
            let sleepMinutes = sleepSeconds > 0 ? Int((sleepSeconds / 60).rounded()) : nil
            guard hrv != nil || resting != nil || sleepMinutes != nil else { return nil }

            let formatter = DateFormatter()
            formatter.calendar = calendar
            formatter.locale = Locale(identifier: "en_US_POSIX")
            formatter.timeZone = calendar.timeZone
            formatter.dateFormat = "yyyy-MM-dd"
            return BiometricPayload(
                subject_id: subjectID,
                summary_date: formatter.string(from: day),
                hrv_ms: hrv,
                resting_heart_rate_bpm: resting,
                sleep_minutes: sleepMinutes,
                source: "apple_healthkit"
            )
        }

        return ExportBatch(
            glucose: glucose,
            biometrics: summaries,
            sourceNotice: "Apple HealthKit samples read after user authorization. Missing samples do not prove access was denied."
        )
    }

    private func query<T: HKSample>(
        type: HKSampleType,
        from start: Date,
        through end: Date
    ) async throws -> [T] {
        try await withCheckedThrowingContinuation { continuation in
            let predicate = HKQuery.predicateForSamples(
                withStart: start, end: end, options: .strictStartDate
            )
            let query = HKSampleQuery(
                sampleType: type,
                predicate: predicate,
                limit: HKObjectQueryNoLimit,
                sortDescriptors: [NSSortDescriptor(key: HKSampleSortIdentifierStartDate, ascending: true)]
            ) { _, samples, error in
                if let error {
                    continuation.resume(throwing: error)
                    return
                }
                continuation.resume(returning: (samples as? [T]) ?? [])
            }
            store.execute(query)
        }
    }

    public enum BridgeError: Error {
        case healthDataUnavailable
        case requiredTypeUnavailable
        case invalidSubjectID
        case invalidDateRange
    }
}
