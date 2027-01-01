"use client";

import { createContext, useContext } from "react";

/** Opens the one Add form from any signed-in screen. */
export const AddJobContext = createContext<() => void>(() => undefined);
export const useAddJob = () => useContext(AddJobContext);
