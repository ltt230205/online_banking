/* Update only this project's existing ChartDB diagram, once per browser. */
(() => {
    "use strict";
    const REVISION = "bank-encrypted-20261127-0005-v1";
    const TARGET_ID = "k98w5ebksbms";
    const STORES = ["diagrams", "db_tables", "db_relationships", "db_dependencies", "areas", "diagram_filters"];
    const request = (operation) => new Promise((resolve, reject) => {
        operation.onsuccess = () => resolve(operation.result);
        operation.onerror = () => reject(operation.error);
    });
    const transactionDone = (transaction) => new Promise((resolve, reject) => {
        transaction.oncomplete = () => resolve();
        transaction.onabort = () => reject(transaction.error || new Error("ChartDB update aborted"));
        transaction.onerror = () => reject(transaction.error);
    });

    async function sync(diagramId) {
        const marker = `bank-schema-applied:${diagramId}`;
        if (localStorage.getItem(marker) === REVISION) return false;
        const response = await fetch("/schema/online_banking.chartdb.json", {cache: "no-store"});
        if (!response.ok) throw new Error("Không tải được schema backend");
        const schema = await response.json();
        const fields = new Set(schema.tables.flatMap((table) => table.fields.map((field) => field.id)));
        if (schema.tables.length !== 13 || fields.size !== 129 || schema.relationships.length !== 21 ||
            schema.relationships.some((edge) => !fields.has(edge.sourceFieldId) || !fields.has(edge.targetFieldId))) {
            throw new Error("Schema không khớp bản backend 13 bảng");
        }
        const databases = await indexedDB.databases();
        if (!databases.some((database) => database.name === "ChartDB")) return false;
        const db = await request(indexedDB.open("ChartDB"));
        try {
            if (STORES.some((name) => !db.objectStoreNames.contains(name))) {
                throw new Error("Phiên bản lưu trữ ChartDB chưa được hỗ trợ");
            }
            const read = db.transaction(STORES, "readonly");
            const finishedReading = transactionDone(read);
            const original = await request(read.objectStore("diagrams").get(diagramId));
            if (!original) {
                await finishedReading;
                return false;
            }
            // Issue all read requests together to keep the IndexedDB transaction active.
            const records = await Promise.all(STORES.slice(1).map((name) => {
                const store = read.objectStore(name);
                return request(name === "diagram_filters" ? store.get(diagramId) :
                    store.index("diagramId").getAll(IDBKeyRange.only(diagramId)));
            }));
            await finishedReading;
            const [oldTables, oldRelationships, oldDependencies, oldAreas, oldFilter] = records;
            // Preserve the old diagram locally before replacing any records.
            const backupKey = `bank-schema-backup:${diagramId}:${REVISION}`;
            if (!localStorage.getItem(backupKey)) {
                localStorage.setItem(backupKey, JSON.stringify({
                    ...original, tables: oldTables, relationships: oldRelationships,
                    dependencies: oldDependencies, areas: oldAreas, filter: oldFilter,
                }));
            }
            const oldByName = new Map(oldTables.map((table) => [table.name, table]));
            const ids = new Map();
            for (const table of schema.tables) {
                const previous = oldByName.get(table.name);
                ids.set(table.id, previous?.id || `bank:${diagramId}:${table.id}`);
                for (const field of table.fields) {
                    ids.set(field.id, previous?.fields.find((item) => item.name === field.name)?.id ||
                        `bank:${diagramId}:${field.id}`);
                }
            }
            const areaIds = new Map(schema.areas.map((area) => [area.id, `bank:${diagramId}:${area.id}`]));
            const tables = schema.tables.map((table) => ({
                ...table, id: ids.get(table.id), diagramId,
                parentAreaId: areaIds.get(table.parentAreaId),
                fields: table.fields.map((field) => ({...field, id: ids.get(field.id)})),
                indexes: table.indexes.map((index) => ({
                    ...index, id: `bank:${diagramId}:${index.id}`,
                    fieldIds: index.fieldIds.map((id) => ids.get(id)),
                })),
            }));
            const relationships = schema.relationships.map((edge) => ({
                ...edge, diagramId,
                id: oldRelationships.find((old) => old.name === edge.name)?.id || `bank:${diagramId}:${edge.id}`,
                sourceTableId: ids.get(edge.sourceTableId), targetTableId: ids.get(edge.targetTableId),
                sourceFieldId: ids.get(edge.sourceFieldId), targetFieldId: ids.get(edge.targetFieldId),
            }));
            const write = db.transaction(STORES, "readwrite");
            const finishedWriting = transactionDone(write);
            for (const [name, rows] of [
                ["db_tables", oldTables], ["db_relationships", oldRelationships],
                ["db_dependencies", oldDependencies], ["areas", oldAreas],
            ]) {
                for (const row of rows) write.objectStore(name).delete(row.id);
            }
            for (const table of tables) write.objectStore("db_tables").put(table);
            for (const edge of relationships) write.objectStore("db_relationships").put(edge);
            for (const area of schema.areas) {
                write.objectStore("areas").put({...area, id: areaIds.get(area.id), diagramId});
            }
            write.objectStore("diagram_filters").delete(diagramId);
            write.objectStore("diagrams").put({
                ...original, name: "Online Banking — Backend gọn", updatedAt: new Date(),
            });
            await finishedWriting;
            localStorage.setItem(marker, REVISION);
            return true;
        } finally {
            db.close();
        }
    }

    window.BankSchemaSync = {sync, revision: REVISION};
    if (location.pathname.replace(/\/$/, "") === `/diagrams/${TARGET_ID}`) {
        window.bankSchemaSyncFinished = sync(TARGET_ID).then((updated) => {
            if (updated) location.reload();
            return updated;
        }).catch((error) => {
            console.error("ChartDB schema sync:", error);
            const note = document.createElement("div");
            note.textContent = "Chưa đồng bộ được schema. Có thể nhập file /schema/online_banking.chartdb.json bằng menu Hành động.";
            Object.assign(note.style, {position: "fixed", bottom: "16px", left: "16px", zIndex: "99999",
                maxWidth: "480px", padding: "12px", color: "#fff", background: "#7c3f11", borderRadius: "8px"});
            document.body.appendChild(note);
            return false;
        });
    }
})();
