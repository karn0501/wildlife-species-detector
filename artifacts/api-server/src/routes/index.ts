import { Router, type IRouter } from "express";
import healthRouter from "./health";
import speciesRouter from "./species";

const router: IRouter = Router();

router.use(healthRouter);
router.use(speciesRouter);

export default router;
