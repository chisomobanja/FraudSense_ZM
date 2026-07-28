import { createAlertsApi, createAuthApi, createBillingApi, createCasesApi, createCommunityApi, createDashboardApi, createEntitiesApi, createFloraApi, createIntelligenceApi, createLeadsApi, createModelsApi, createResearchApi, createScreenshotsApi, createTrainingApi, createTransactionsApi, createUsersApi } from "./clients";
import { createApiClient } from "./http";

const api = createApiClient();

export const authApi = createAuthApi(api);
export const transactionsApi = createTransactionsApi(api);
export const alertsApi = createAlertsApi(api);
export const casesApi = createCasesApi(api);
export const dashboardApi = createDashboardApi(api);
export const modelsApi = createModelsApi(api);
export const entitiesApi = createEntitiesApi(api);
export const usersApi = createUsersApi(api);
export const communityApi = createCommunityApi(api);
export const screenshotsApi = createScreenshotsApi(api);
export const leadsApi = createLeadsApi(api);
export const researchApi = createResearchApi(api);
export const billingApi = createBillingApi(api);
export const trainingApi = createTrainingApi(api);
export const intelligenceApi = createIntelligenceApi(api);
export const floraApi = createFloraApi(api);

export default api;
