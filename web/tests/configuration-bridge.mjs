import { readFileSync } from "node:fs";
import { webcrypto } from "node:crypto";

import {
    canonicalStringify,
    serializeConfiguration,
    configurationFingerprint,
    sha256,
    createSubmissionPackage,
    verifySubmissionIntegrity,
    verifySubmissionAgainstBase,
    serializeSubmissionPackage
} from "../js/configuration.js";

if (!globalThis.crypto) {
    globalThis.crypto = webcrypto;
}

async function execute(request) {
    switch (request.operation) {
        case "canonical":
            return canonicalStringify(request.value);

        case "serialize":
            return serializeConfiguration(
                request.configuration,
                request.pretty
            );

        case "sha256":
            return await sha256(request.value);

        case "fingerprint":
            return await configurationFingerprint(
                request.configuration
            );

        case "create-submission":
            return await createSubmissionPackage(
                request.original,
                request.proposed
            );

        case "verify-integrity":
            await verifySubmissionIntegrity(
                request.submission
            );
            return true;

        case "verify-base":
            await verifySubmissionAgainstBase(
                request.submission,
                request.original
            );
            return true;

        case "serialize-submission":
            return await serializeSubmissionPackage(
                request.submission,
                request.pretty
            );

        default:
            throw new Error(
                "Unsupported compatibility operation"
            );
    }
}

try {
    const input = readFileSync(0, "utf8");
    const request = JSON.parse(input);
    const result = await execute(request);

    process.stdout.write(
        JSON.stringify({
            success: true,
            result
        }) + "\n"
    );

} catch (error) {
    process.stdout.write(
        JSON.stringify({
            success: false,
            error: error.message
        }) + "\n"
    );

    process.exitCode = 1;
}
