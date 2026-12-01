import {
    canonicalStringify,
    validateConfigurationTransition
} from "./configuration.js";


// Compare values independently of object property order.

function equalValues(left, right) {
    return canonicalStringify(left) ===
        canonicalStringify(right);
}


// Inspect field-level changes for an existing track.

export function inspectTrackChanges(original, proposed) {

    const fields = new Set([
        ...Object.keys(original),
        ...Object.keys(proposed)
    ]);

    fields.delete("id");

    const changes = [];

    for (const field of [...fields].sort()) {

        const hadField = Object.hasOwn(original, field);
        const hasField = Object.hasOwn(proposed, field);

        if (!hadField && hasField) {

            changes.push({
                field,
                operation: "added",
                before: null,
                after: structuredClone(proposed[field])
            });

        } else if (hadField && !hasField) {

            changes.push({
                field,
                operation: "removed",
                before: structuredClone(original[field]),
                after: null
            });

        } else if (
            !equalValues(original[field], proposed[field])
        ) {

            changes.push({
                field,
                operation: "modified",
                before: structuredClone(original[field]),
                after: structuredClone(proposed[field])
            });
        }
    }

    return changes;
}


// Inspect complete configuration changes.

export function inspectConfigurationChanges(
    original,
    proposed
) {

    validateConfigurationTransition(original, proposed);

    const originalTracks = new Map(
        original.tracks.map(track => [track.id, track])
    );

    const added = [];
    const modified = [];
    const unchanged = [];

    for (const track of proposed.tracks) {

        const previous = originalTracks.get(track.id);

        if (!previous) {

            added.push(structuredClone(track));

            continue;
        }

        const changes = inspectTrackChanges(
            previous,
            track
        );

        if (changes.length > 0) {

            modified.push({
                id: track.id,
                name: track.name,
                changes
            });

        } else {

            unchanged.push(track.id);
        }
    }

    const before = original.tracks.map(track => track.id);

    const after = proposed.tracks.map(track => track.id);

    const existingOrder = after.filter(
        id => originalTracks.has(id)
    );

    const orderChanged = !equalValues(
        before,
        existingOrder
    );

    const changedFields = modified.reduce(
        (total, track) => total + track.changes.length,
        0
    );

    return {
        summary: {
            original_tracks: original.tracks.length,
            proposed_tracks: proposed.tracks.length,
            added: added.length,
            modified: modified.length,
            unchanged: unchanged.length,
            changed_fields: changedFields,
            order_changed: orderChanged
        },

        added,

        modified,

        unchanged,

        ordering: {
            changed: orderChanged,
            before,
            after
        }
    };
}


// Inspect a configuration directly from a track draft.

export function inspectDraftChanges(draft) {

    if (
        !draft ||
        typeof draft.getOriginal !== "function" ||
        typeof draft.getConfig !== "function"
    ) {

        throw new Error("Invalid configuration draft");
    }

    return inspectConfigurationChanges(
        draft.getOriginal(),
        draft.getConfig()
    );
}
