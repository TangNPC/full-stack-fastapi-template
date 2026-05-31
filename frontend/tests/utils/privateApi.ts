import { OpenAPI, UsersService } from "../../src/client"

OpenAPI.BASE = `${process.env.VITE_API_URL}`

export const createUser = async ({
  email,
  password,
}: {
  email: string
  password: string
}) => {
  const username = email.split("@")[0] || `user-${Date.now()}`

  return await UsersService.createUser({
    requestBody: {
      username,
      email,
      password,
    },
  })
}
