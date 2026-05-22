import DeleteConfirmation from "./DeleteConfirmation"

const DeleteAccount = () => {
  return (
    <div className="max-w-xl rounded-lg border border-destructive/30 bg-destructive/5 p-5">
      <h3 className="font-semibold text-destructive">删除账户</h3>
      <p className="mt-1 text-sm text-muted-foreground">
        该操作不可恢复，会永久删除当前账户及关联数据。请确认你已经完成必要备份。
      </p>
      <div className="mt-4">
        <DeleteConfirmation />
      </div>
    </div>
  )
}

export default DeleteAccount
