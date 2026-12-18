import { SQL } from "bun";

const url = process.env.DATABASE_URL;
if (url === undefined || url === "") throw new Error("Set DATABASE_URL.");

export const sql = new SQL(url);
